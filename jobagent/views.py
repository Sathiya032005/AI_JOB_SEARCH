"""HTTP API. Users sign in with email + password and get a signed bearer token."""
from __future__ import annotations

import asyncio
import inspect
import json
import re
from pathlib import Path
from typing import Literal

from asgiref.sync import sync_to_async
from django.contrib.auth.hashers import make_password
from django.db import DataError, IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from pydantic import BaseModel, SecretStr, ValidationError

from . import jobsearch
from . import workflow as wf
from .adapters import Mode, adapter_for
from .auth import make_token, read_token, throttle
from .config import settings
from .matching import Candidate
from .memory import ApplicationMemory
from .models import (Application, JobMatch, User, UserPlatformCredential, UserPlatformSession,
                     UserSearchPreference)
from .resume import MAX_BYTES, ResumeError, extract_text, parse_resume
from .sessions import broker, delete_session

_background: set[asyncio.Task] = set()  # keeps running sign-ins from being garbage collected


class ApiError(Exception):
    def __init__(self, status: int, detail):
        super().__init__(detail)
        self.status, self.detail = status, detail


def route(*, public: bool = False, **handlers):
    """One URL with a handler per HTTP method: route(GET=fn, PUT=fn)."""

    @csrf_exempt
    async def view(request, **params):
        handler = handlers.get(request.method)
        if handler is None:
            return JsonResponse({"detail": "Method not allowed"}, status=405)
        try:
            if not public:
                token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
                uid = read_token(token) if token else None
                if uid is None or not await User.objects.filter(pk=uid).aexists():
                    raise ApiError(401, "Please sign in")
                params["uid"] = uid
            if inspect.iscoroutinefunction(handler):
                out = await handler(request, **params)
            else:
                out = await sync_to_async(handler)(request, **params)
        except ApiError as e:
            return JsonResponse({"detail": e.detail}, status=e.status)
        except (wf.WorkflowError, ValueError) as e:
            return JsonResponse({"detail": str(e)}, status=400)
        except DataError:
            return JsonResponse({"detail": "Some of the text contains characters that can't be saved"}, status=400)
        return JsonResponse(out, safe=False)

    return view


def body(request, model: type[BaseModel] | None = None):
    if b"\\u0000" in request.body:  # PostgreSQL can't store this character
        raise ApiError(400, "Some of the text contains characters that can't be saved")
    try:
        data = json.loads(request.body or b"null")
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ApiError(400, "Invalid JSON")
    if model is None:
        if not isinstance(data, dict):
            raise ApiError(422, "Expected a JSON object")
        return data
    try:
        return model.model_validate(data)
    except ValidationError as e:  # never echo the input back: it can hold a password
        raise ApiError(422, "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()))


# ----------------------------------------------------------- users/profile
class Credentials(BaseModel):
    email: str
    password: SecretStr


def _norm_email(e: str) -> str:
    e = e.strip().lower()
    if len(e) > 320 or not re.fullmatch(r"[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+", e):
        raise ApiError(400, "Enter a valid email address")
    return e


def register(request):
    data = body(request, Credentials)
    email, pw = _norm_email(data.email), data.password.get_secret_value()
    if len(pw) < 8:
        raise ApiError(400, "Password must be at least 8 characters")
    try:
        with transaction.atomic():
            u = User.objects.create(email=email, password=make_password(pw), profile={})
    except IntegrityError:
        raise ApiError(400, "An account with this email already exists. Sign in instead.")
    return {"token": make_token(u.id), "email": u.email, "new": True}


def login(request):
    data = body(request, Credentials)
    email = _norm_email(data.email)
    if throttle.blocked(email):
        raise ApiError(429, "Too many attempts. Try again in 15 minutes.")
    u = User.objects.filter(email=email).first()
    if not u or not u.check_password(data.password.get_secret_value()):
        throttle.fail(email)
        raise ApiError(401, "Wrong email or password")
    throttle.reset(email)
    return {"token": make_token(u.id), "email": u.email, "new": not u.profile}


def get_profile(request, uid):
    u = User.objects.get(pk=uid)
    return {"email": u.email, "profile": u.profile or {}}


def set_profile(request, uid):
    """Profile as extracted from resume AND confirmed by the user."""
    u = User.objects.get(pk=uid)
    u.profile = body(request)
    u.save(update_fields=["profile"])
    return u.profile


# ----------------------------------------------------------- resumes
def resume_dir(uid: int) -> Path:
    return Path(settings.data_dir).resolve() / "resumes" / str(uid)


def own_resume(uid: int, path: str | None) -> str | None:
    """Only the user's own uploads may be attached: never another file on the server."""
    if not path:
        return None
    p = Path(path).resolve()
    if p.parent != resume_dir(uid) or not p.is_file():
        raise ApiError(400, "Choose one of your uploaded resumes")
    return str(p)


def upload_resume(request, uid):
    file = request.FILES.get("file")
    if file is None:
        raise ApiError(422, "No file was uploaded")
    name = Path((file.name or "").replace("\\", "/")).name
    if Path(name).suffix.lower() not in (".pdf", ".doc", ".docx"):
        raise ApiError(400, "Resume must be PDF or Word")
    if file.size > MAX_BYTES:
        raise ApiError(400, "Resume must be smaller than 5 MB")
    d = resume_dir(uid)
    d.mkdir(parents=True, exist_ok=True)
    dest = d / name
    dest.write_bytes(file.read())
    parsed, warning = {}, None
    try:
        parsed = parse_resume(extract_text(dest))
    except ResumeError as e:
        warning = str(e)  # the file can still be attached to applications
    return {"path": str(dest), "name": dest.name, "parsed": parsed, "warning": warning}


def list_resumes(request, uid):
    d = resume_dir(uid)
    return [{"path": str(f), "name": f.name} for f in sorted(d.glob("*"))] if d.exists() else []


# ----------------------------------------------------------- platform accounts
class ConnectBody(BaseModel):
    login_url: str
    username: str
    password: SecretStr          # never echoed, logged, or stored
    store_session: bool = False  # explicit consent to keep encrypted cookies


async def connect(request, uid, platform):  # the sign-in key comes from the URL, not the path
    data = body(request, ConnectBody)
    if not jobsearch.safe_url(data.login_url):
        raise ApiError(400, "Sign-in page must start with http:// or https://")
    adapter = adapter_for(data.login_url)
    if adapter.mode == Mode.ASSISTED:  # never take a password we won't use
        raise ApiError(400, "This site doesn't allow apps to sign in for you. Sign in on the site in your own browser.")
    if not adapter.requires_login:
        raise ApiError(400, "Only Workday company sign-in pages are supported here")
    task = asyncio.create_task(wf.connect_account(uid, adapter.session_key(data.login_url), data.login_url,
                                                  data.username,
                                                  data.password.get_secret_value(), data.store_session))
    _background.add(task)
    task.add_done_callback(_background.discard)
    return {"status": "connecting", "hint": "Watch /me/notifications for OTP requests"}


def platform_status(request, uid):
    sess = {s.platform: s for s in UserPlatformSession.objects.filter(user_id=uid)}
    return [{"platform": c.platform, "username": c.username,
             "session": sess[c.platform].status if c.platform in sess else "none",
             "expires_at": sess[c.platform].expires_at if c.platform in sess else None}
            for c in UserPlatformCredential.objects.filter(user_id=uid).order_by("id")]


def disconnect(request, uid, platform):
    delete_session(uid, platform)
    UserPlatformCredential.objects.filter(user_id=uid, platform=platform).delete()
    return {"status": "disconnected"}


def delete_saved_session(request, uid, platform):
    delete_session(uid, platform)
    return {"status": "deleted"}


class InputBody(BaseModel):
    value: SecretStr


async def provide_input(request, uid, key):
    """Supply OTP / verification input the automation is paused on. Async: it wakes a waiting task."""
    if not broker.resolve(uid, key, body(request, InputBody).value.get_secret_value()):
        raise ApiError(404, "Nothing is waiting for this input")
    return {"status": "resumed"}


async def notifications(request, uid):
    return {"waiting_for": broker.pending(uid), "items": broker.notifications.pop(uid, [])}


# ----------------------------------------------------------- memory
def list_answers(request, uid):
    return [{"id": r.id, "question": r.question, "category": r.category, "answer": r.answer,
             "source": r.source, "confirmed": r.confirmed, "reuse": r.reuse_permission,
             "updated_at": r.updated_at} for r in ApplicationMemory(uid).list()]


class AnswerEdit(BaseModel):
    answer: str
    reuse_permission: Literal["auto", "suggest", "ask"] | None = None


def edit_answer(request, uid, answer_id):
    data = body(request, AnswerEdit)
    ApplicationMemory(uid).update(answer_id, data.answer, data.reuse_permission)
    return {"status": "updated"}


def delete_answer(request, uid, answer_id):
    ApplicationMemory(uid).delete(answer_id)
    return {"status": "deleted"}


# ----------------------------------------------------------- applications
class JobIn(BaseModel):
    company: str
    title: str
    location: str | None = None
    url: str
    match_score: float | None = None
    resume_path: str | None = None


def create_application(request, uid):
    data = body(request, JobIn)
    if not jobsearch.safe_url(data.url):
        raise ApiError(400, "Job link must start with http:// or https://")
    resume = own_resume(uid, data.resume_path)
    job = wf.upsert_job(company=data.company, title=data.title, location=data.location, url=data.url,
                        match_score=data.match_score)
    a = wf.queue_application(uid, job.id, resume)
    return {"id": a.id, "status": a.status}


async def prepare(request, uid, app_id):
    return {"status": await wf.prepare(app_id, uid)}


def pending_questions(request, uid, app_id):
    return wf.get_application(app_id, uid).pending_questions


def submit_answers(request, uid, app_id):
    answers = body(request)
    if not all(isinstance(v, dict) for v in answers.values()):
        raise ApiError(422, "Each answer must be an object")
    a = wf.answer_questions(app_id, uid, answers)
    return {"status": a.status, "remaining": a.pending_questions}


class AppEdit(BaseModel):
    resume_path: str | None = None
    cover_letter: str | None = None
    values: dict[str, str] | None = None


def edit_application(request, uid, app_id):
    data = body(request, AppEdit)
    a = wf.get_application(app_id, uid)
    if a.status in (wf.AppStatus.SUBMITTING, wf.AppStatus.SUBMITTED):
        raise ApiError(400, "Application already submitted")
    if data.resume_path is not None:
        a.resume_path = own_resume(uid, data.resume_path)
    if data.cover_letter is not None:
        a.cover_letter = data.cover_letter
    if data.values:
        a.filled_values = {**(a.filled_values or {}), **data.values}
    if a.status == wf.AppStatus.APPROVED:
        a.status = wf.AppStatus.AWAITING_REVIEW  # any edit invalidates approval
    a.save()
    return {"status": a.status}


def review(request, uid, app_id):
    return wf.build_review(app_id, uid)


class Decision(BaseModel):
    decision: str      # approve | draft | cancel
    snapshot_hash: str


def decision(request, uid, app_id):
    data = body(request, Decision)
    return {"status": wf.decide(app_id, uid, data.decision, data.snapshot_hash).status}


async def submit(request, uid, app_id):
    return {"status": await wf.submit(app_id, uid)}


def list_apps(request, uid):
    return [{"id": a.id, "company": a.job.company, "title": a.job.title, "status": a.status,
             "location": a.job.location, "url": a.job.url, "platform": a.job.platform,
             "pending": len(a.pending_questions or []), "updated_at": a.updated_at,
             "confirmation": a.confirmation_ref, "submitted_at": a.submitted_at, "failure": a.failure_reason}
            for a in Application.objects.filter(user_id=uid).select_related("job").order_by("id")]


# ----------------------------------------------------------- job search
class SearchLink(BaseModel):
    name: str = ""
    url: str


class Preferences(BaseModel):
    titles: list[str] = []
    location: str = ""
    companies: list[str] = []   # Greenhouse / Lever / Ashby career page links
    links: list[SearchLink] = []  # the user's own search URLs, with {query} and {location}


def _prefs(uid: int) -> dict:
    row = UserSearchPreference.objects.filter(user_id=uid).first()
    return dict(row.data or {}) if row else {}


def _candidate(uid: int) -> tuple[Candidate, dict]:
    prefs = _prefs(uid)
    c = Candidate.from_profile(User.objects.get(pk=uid).profile or {}, prefs)
    if not (c.titles or c.skills):
        raise ApiError(400, "Upload your resume and save your profile first, so we know what to search for")
    return c, prefs


def get_preferences(request, uid):
    return _prefs(uid)


def set_preferences(request, uid):
    data = body(request, Preferences)
    for url in data.companies:
        if not jobsearch.parse_board(url):
            raise ApiError(400, f"Not a Greenhouse, Lever or Ashby careers link: {url}")
    for link in data.links:
        if not jobsearch.safe_url(link.url.replace("{query}", "q").replace("{location}", "l")):
            raise ApiError(400, f"Search link must start with http:// or https://: {link.url}")
    row, _ = UserSearchPreference.objects.update_or_create(user_id=uid, defaults={"data": data.model_dump()})
    return row.data


def get_search_links(request, uid):
    prefs = _prefs(uid)
    c = Candidate.from_profile(User.objects.get(pk=uid).profile or {}, prefs)
    return jobsearch.search_links(c, prefs.get("links"))


@transaction.atomic
def _store_matches(uid: int, out: dict) -> None:
    """Replace the previous untouched results; keep what the user applied to or hid."""
    old = {m.job_id: m for m in JobMatch.objects.select_for_update().filter(user_id=uid)}
    found = set()
    for p, m in out["results"]:
        job = wf.upsert_job(company=p.company, title=p.title, location=p.location, url=p.url)
        job.raw = {"source": p.source, "posted": p.posted, "salary": p.salary, "url": p.url,
                   "description": p.description[:4000]}
        job.save(update_fields=["raw"])
        row = old.get(job.id) or JobMatch(user_id=uid, job_id=job.id)
        old[job.id] = row
        row.score, row.matched, row.missing, row.note = m.score, m.matched, m.missing, m.note
        row.found_at = timezone.now()
        row.save()
        found.add(job.id)
    if any(s["ok"] for s in out["sources"]):
        stale = [m.id for job_id, m in old.items() if job_id not in found and m.status == "new"]
        JobMatch.objects.filter(id__in=stale).delete()


async def search_jobs(request, uid):
    c, prefs = await sync_to_async(_candidate)(uid)
    elsewhere = request.GET.get("include_elsewhere", "").lower() in ("1", "true")
    out = await jobsearch.search(c, prefs, include_elsewhere=elsewhere)
    await sync_to_async(_store_matches)(uid, out)
    return {"found": len(out["results"]), "scanned": out["scanned"], "sources": out["sources"]}


def list_matches(request, uid):
    rows = JobMatch.objects.filter(user_id=uid).select_related("job").order_by("-score", "id")
    return [{"id": m.id, "score": m.score, "matched": m.matched, "missing": m.missing, "note": m.note,
             "status": m.status, "company": m.job.company, "title": m.job.title, "location": m.job.location,
             "url": (m.job.raw or {}).get("url") or m.job.url, "platform": m.job.platform,
             "source": (m.job.raw or {}).get("source"), "posted": (m.job.raw or {}).get("posted"),
             "salary": (m.job.raw or {}).get("salary")} for m in rows]


class MatchStatus(BaseModel):
    status: Literal["new", "applied", "hidden"]


def set_match_status(request, uid, match_id):
    data = body(request, MatchStatus)
    if not JobMatch.objects.filter(pk=match_id, user_id=uid).update(status=data.status):
        raise ApiError(404, "Job not found")
    return {"status": data.status}


# ----------------------------------------------------------- app screens
STATIC = Path(__file__).parent / "static"


def static_file(name: str, content_type: str):
    def view(request):
        return HttpResponse((STATIC / name).read_bytes(), content_type=content_type)
    return view


def health(request):
    return JsonResponse({"ok": True})
