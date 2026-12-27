"""HTTP API. Users sign in with email + password and get a signed bearer token."""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
import re
from pathlib import Path
from typing import Literal

from asgiref.sync import sync_to_async
from django.contrib.auth.hashers import make_password
from django.db import DataError, IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from pydantic import BaseModel, Field, SecretStr, ValidationError

from ..applications import tracker
from ..applications import workflow as wf
from ..applications.adapters import Mode, adapter_for
from ..applications.memory import ApplicationMemory
from ..applications.sessions import broker, delete_session
from ..assist import ai
from ..career.resume import MAX_BYTES, ResumeError, extract_text, parse_resume
from ..config import settings
from ..jobs import jobsearch
from ..jobs.matching import Candidate, apply_semantic
from ..models import (
    Application,
    CareerDocument,
    InterviewSession,
    Job,
    JobMatch,
    User,
    UserPlatformCredential,
    UserPlatformSession,
    UserSearchPreference,
    UserSettings,
)
from ..security import client_ip, is_public_url, password_problem
from .auth import ip_throttle, make_token, read_token_claims, register_throttle, throttle, token_matches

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
                claims = read_token_claims(token) if token else None
                pw = None if claims is None else await User.objects.filter(pk=claims[0]).values_list(
                    "password", flat=True).afirst()
                if pw is None or not token_matches(claims[1], pw):  # unknown user, or password changed since
                    raise ApiError(401, "Please sign in")
                params["uid"] = claims[0]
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
        return out if isinstance(out, HttpResponse) else JsonResponse(out, safe=False)

    view.handlers, view.public = handlers, public  # read by the API description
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
    ip = client_ip(request)
    if register_throttle.blocked(ip):
        raise ApiError(429, "Too many sign-ups from this network. Try again later.")
    register_throttle.fail(ip)
    email, pw = _norm_email(data.email), data.password.get_secret_value()
    problem = password_problem(pw, email)
    if problem:
        raise ApiError(400, problem)
    try:
        with transaction.atomic():
            u = User.objects.create(email=email, password=make_password(pw), profile={})
    except IntegrityError:
        raise ApiError(400, "An account with this email already exists. Sign in instead.")
    return {"token": make_token(u.id, u.password), "email": u.email, "new": True}


def login(request):
    data = body(request, Credentials)
    email = _norm_email(data.email)
    ip = client_ip(request)
    key = f"{ip}|{email}"
    if throttle.blocked(key) or ip_throttle.blocked(ip):
        raise ApiError(429, "Too many attempts. Try again in 15 minutes.")
    u = User.objects.filter(email=email).first()
    if u is None:  # same work as a real check, so response time doesn't reveal which emails exist
        make_password(data.password.get_secret_value())
    if not u or not u.check_password(data.password.get_secret_value()):
        throttle.fail(key)
        ip_throttle.fail(ip)
        raise ApiError(401, "Wrong email or password")
    throttle.reset(key)
    return {"token": make_token(u.id, u.password), "email": u.email, "new": not u.profile}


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


MAX_RESUMES = 20
_MAGIC = {".pdf": (b"%PDF-",), ".docx": (b"PK\x03\x04",), ".doc": (b"\xd0\xcf\x11\xe0", b"PK\x03\x04")}


def _looks_like(ext: str, data: bytes) -> bool:
    """Check the file's own header, not just the name the browser sent."""
    head = data[:1024].lstrip(b"\xef\xbb\xbf") if ext == ".pdf" else data[:8]
    return any((b"%PDF-" in head[:1024]) if m == b"%PDF-" else head.startswith(m) for m in _MAGIC[ext])


def upload_resume(request, uid):
    file = request.FILES.get("file")
    if file is None:
        raise ApiError(422, "No file was uploaded")
    raw_name = Path((file.name or "").replace("\\", "/")).name
    ext = Path(raw_name).suffix.lower()
    if ext not in (".pdf", ".doc", ".docx"):
        raise ApiError(400, "Resume must be PDF or Word")
    if file.size > MAX_BYTES:
        raise ApiError(400, "Resume must be smaller than 5 MB")
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or not _looks_like(ext, data):
        raise ApiError(400, "That file isn't a valid PDF or Word document")
    stem = re.sub(r"[^\w.\- ]", "_", Path(raw_name).stem).strip(" .")[:80] or "resume"
    name = stem + ext  # no path tricks, control characters or Windows-reserved punctuation
    d = resume_dir(uid)
    d.mkdir(parents=True, exist_ok=True)
    if not (d / name).exists() and sum(1 for _ in d.glob("*")) >= MAX_RESUMES:
        raise ApiError(400, f"You can keep up to {MAX_RESUMES} resumes. Re-upload under an existing name to replace one.")
    dest = d / name
    dest.write_bytes(data)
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
    if not jobsearch.safe_url(data.login_url) or not is_public_url(data.login_url):
        raise ApiError(400, "Sign-in page must be a public http:// or https:// address")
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
    if not jobsearch.safe_url(data.url) or not is_public_url(data.url):
        raise ApiError(400, "Job link must be a public http:// or https:// address")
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
    companies: list[str] = []   # Greenhouse / Lever / Ashby / SmartRecruiters links
    links: list[SearchLink] = []  # the user's own search URLs, with {query} and {location}
    min_salary: int | None = Field(None, ge=0, le=10**10)  # per year
    salary_currency: str = Field("INR", pattern=r"^[A-Z]{3}$")
    work_mode: Literal["", "remote", "hybrid", "onsite"] = ""


def user_settings(uid: int) -> dict:
    row = UserSettings.objects.filter(user_id=uid).first()
    return dict(row.data or {}) if row else {}


def save_setting(uid: int, key: str, value) -> None:
    with transaction.atomic():
        UserSettings.objects.get_or_create(user_id=uid)
        row = UserSettings.objects.select_for_update().get(user_id=uid)
        row.data = {**(row.data or {}), key: value}
        row.save()


def _prefs(uid: int) -> dict:
    row = UserSearchPreference.objects.filter(user_id=uid).first()
    return dict(row.data or {}) if row else {}


def _candidate(uid: int) -> tuple[Candidate, dict]:
    prefs = _prefs(uid)
    c = Candidate.from_profile(User.objects.get(pk=uid).profile or {}, prefs, user_settings(uid).get("weights"))
    if not (c.titles or c.skills):
        raise ApiError(400, "Upload your resume and save your profile first, so we know what to search for")
    return c, prefs


def get_preferences(request, uid):
    return _prefs(uid)


def set_preferences(request, uid):
    data = body(request, Preferences)
    for url in data.companies:
        if not jobsearch.parse_board(url):
            raise ApiError(400, f"Not a Greenhouse, Lever, Ashby or SmartRecruiters careers link: {url}")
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
def _store_matches(uid: int, out: dict) -> dict:
    """Replace the previous untouched results; keep what the user saved, applied to or hid.
    Returns the ids of matches this user had not seen before."""
    old = {m.job_id: m for m in JobMatch.objects.select_for_update().filter(user_id=uid)}
    found, jobs, new, seen = set(), {}, [], {}
    for p, m in out["results"]:
        job = wf.upsert_job(company=p.company, title=p.title, location=p.location, url=p.url)
        job.raw = {"source": p.source, "posted": p.posted, "salary": p.salary, "url": p.url,
                   "description": p.description[:4000], **p.extras()}
        jobs[job.id] = job
        first_time = job.id not in old
        row = old.get(job.id) or JobMatch(user_id=uid, job_id=job.id)
        old[job.id] = row
        row.score, row.matched, row.missing, row.note = m.score, m.matched, m.missing, m.note
        row.details = m.details
        row.found_at = timezone.now()
        if first_time:
            new.append(row)
        elif row.pk:  # a second posting of a job that is new in this search updates the row created below
            seen[row.pk] = row
        found.add(job.id)
    Job.objects.bulk_update(jobs.values(), ["raw"], batch_size=50)
    JobMatch.objects.bulk_create(new)
    JobMatch.objects.bulk_update(seen.values(), ["score", "matched", "missing", "note", "details", "found_at"], batch_size=50)
    if any(s["ok"] for s in out["sources"]):
        # A job the user made a document for or practised for is being worked on, saved or not.
        busy = {i for model in (CareerDocument, InterviewSession) for i in model.objects.filter(user_id=uid).values_list("job_id", flat=True)}
        stale = [m.id for job_id, m in old.items() if job_id not in found and job_id not in busy and m.status == "new"]
        JobMatch.objects.filter(id__in=stale).delete()
    return {"new": [row.id for row in new]}


def rescore(c: Candidate, results: list) -> list:
    """Use the local embedding model for the similarity part of the score, when there is one."""
    if not results:
        return results
    vectors = ai.embed([c.text()[:3000], *(f"{p.title}\n{p.description[:1500]}" for p, _ in results)], budget=20)
    if vectors:
        for (_, m), v in zip(results, vectors[1:]):
            apply_semantic(m, (ai.cosine(vectors[0], v) - 0.5) / 0.35)  # unrelated text sits near 0.55 in these models
        results.sort(key=lambda r: -r[1].score)
    return results


async def search_jobs(request, uid):
    c, prefs = await sync_to_async(_candidate)(uid)
    elsewhere = request.GET.get("include_elsewhere", "").lower() in ("1", "true")
    query = (request.GET.get("q") or "").strip()[:100]
    out = await jobsearch.search(c, prefs, include_elsewhere=elsewhere, query=query, employer_jobs=True)
    out["results"] = await asyncio.to_thread(rescore, c, out["results"])
    stored = await sync_to_async(_store_matches)(uid, out)
    return {"found": len(out["results"]), "new": len(stored["new"]), "scanned": out["scanned"], "sources": out["sources"], "query": query}


def list_matches(request, uid):
    """Query params: q, min_score, remote, platform, status, source, sort (score|newest|salary|company), limit, offset."""
    from ..jobs import analytics
    rows = JobMatch.objects.filter(user_id=uid).select_related("job").order_by("-score", "id")
    return analytics.match_list(rows, request.GET)


class MatchStatus(BaseModel):
    status: Literal["new", "saved", "applied", "hidden"]


def set_match_status(request, uid, match_id):
    data = body(request, MatchStatus)
    match = JobMatch.objects.filter(pk=match_id, user_id=uid).first()
    if match is None:
        raise ApiError(404, "Job not found")
    tracker.match_status_changed(uid, match, data.status)
    return {"status": data.status}


# ----------------------------------------------------------- coaching
class CoverLetterRequest(BaseModel):
    tone: Literal["professional", "enthusiastic", "concise"] = "professional"
    use_ai: bool = True


def _coach_inputs(uid: int, match_id: int) -> tuple[dict, dict]:
    m = JobMatch.objects.select_related("job").filter(pk=match_id, user_id=uid).first()
    if m is None:
        raise ApiError(404, "Job not found")
    profile = User.objects.get(pk=uid).profile or {}
    if not profile:
        raise ApiError(400, "Save your profile first, so we can compare it with this job")
    j = m.job
    return profile, {"company": j.company, "title": j.title, "description": (j.raw or {}).get("description") or ""}


async def make_cover_letter(request, uid, match_id):
    from ..career import coach
    data = CoverLetterRequest.model_validate({}) if not request.body else body(request, CoverLetterRequest)
    profile, job = await sync_to_async(_coach_inputs)(uid, match_id)
    choice = (await sync_to_async(user_settings)(uid)).get("ai", "auto")
    return await asyncio.to_thread(coach.cover_letter, profile, tone=data.tone, use_ai=data.use_ai and choice != "off",
                                   choice=choice, **job)


def get_resume_tips(request, uid, match_id):
    from ..career import coach
    profile, job = _coach_inputs(uid, match_id)
    return coach.resume_tips(profile, title=job["title"], description=job["description"])


# ----------------------------------------------------------- health and numbers
def health(request):
    """Liveness + database check for load balancers and Docker health checks."""
    try:
        from django.db import connection
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    except Exception:  # noqa: BLE001 - never leak connection details to the caller
        logging.getLogger("jobagent").exception("health check failed")
        return JsonResponse({"ok": False, "db": "down"}, status=503)
    return JsonResponse({"ok": True, "db": "up"})


def my_stats(request, uid):
    from ..jobs import analytics
    return analytics.compute_stats(uid)
