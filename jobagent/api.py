"""HTTP API. Users sign in with email + password and get a signed bearer token."""
from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, SecretStr
from sqlalchemy import select

from . import workflow as wf
from .auth import hash_password, make_token, read_token, throttle, verify_password
from .db import Application, SessionLocal, User, UserPlatformCredential, UserPlatformSession, init_db
from .memory import ApplicationMemory
from .sessions import broker, browsers, delete_session


@asynccontextmanager
async def lifespan(_):
    init_db()
    yield
    await browsers.close()


app = FastAPI(title="Job Application Agent", lifespan=lifespan)


def db_dep():
    with SessionLocal() as db:
        yield db


def current_user(authorization: str = Header("")) -> int:
    uid = read_token(authorization.removeprefix("Bearer ").strip()) if authorization else None
    if uid is None:
        raise HTTPException(401, "Please sign in")
    return uid


def guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except (wf.WorkflowError, ValueError) as e:
        raise HTTPException(400, str(e))


# ----------------------------------------------------------- users/profile
class Credentials(BaseModel):
    email: str
    password: SecretStr


def _norm_email(e: str) -> str:
    e = e.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e):
        raise HTTPException(400, "Enter a valid email address")
    return e


@app.post("/auth/register")
def register(body: Credentials, db=Depends(db_dep)):
    email, pw = _norm_email(body.email), body.password.get_secret_value()
    if len(pw) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
    if db.scalars(select(User).where(User.email == email)).first():
        raise HTTPException(400, "An account with this email already exists. Sign in instead.")
    u = User(email=email, password_hash=hash_password(pw), profile={})
    db.add(u)
    db.commit()
    return {"token": make_token(u.id), "email": u.email, "new": True}


@app.post("/auth/login")
def login(body: Credentials, db=Depends(db_dep)):
    email = _norm_email(body.email)
    if throttle.blocked(email):
        raise HTTPException(429, "Too many attempts. Try again in 15 minutes.")
    u = db.scalars(select(User).where(User.email == email)).first()
    if not u or not verify_password(body.password.get_secret_value(), u.password_hash):
        throttle.fail(email)
        raise HTTPException(401, "Wrong email or password")
    throttle.reset(email)
    return {"token": make_token(u.id), "email": u.email, "new": not u.profile}


@app.get("/me/profile")
def get_profile(uid: int = Depends(current_user), db=Depends(db_dep)):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "User not found")
    return {"email": u.email, "profile": u.profile or {}}


@app.post("/me/resume")
async def upload_resume(file: UploadFile = File(...), uid: int = Depends(current_user)):
    from .config import settings
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".pdf", ".doc", ".docx"):
        raise HTTPException(400, "Resume must be PDF or Word")
    d = Path(settings.data_dir).resolve() / "resumes" / str(uid)
    d.mkdir(parents=True, exist_ok=True)
    dest = d / Path(file.filename).name
    dest.write_bytes(await file.read())
    return {"path": str(dest), "name": dest.name}


@app.get("/me/resumes")
def list_resumes(uid: int = Depends(current_user)):
    from .config import settings
    d = Path(settings.data_dir).resolve() / "resumes" / str(uid)
    return [{"path": str(f), "name": f.name} for f in sorted(d.glob("*"))] if d.exists() else []


@app.put("/me/profile")
def set_profile(profile: dict, uid: int = Depends(current_user), db=Depends(db_dep)):
    """Profile as extracted from resume AND confirmed by the user."""
    u = db.get(User, uid)
    u.profile = profile
    db.commit()
    return u.profile


# ----------------------------------------------------------- platform accounts
class ConnectBody(BaseModel):
    login_url: str
    username: str
    password: SecretStr          # never echoed, logged, or stored
    store_session: bool = False  # explicit consent to keep encrypted cookies


@app.post("/me/platforms/{platform}/connect")
async def connect(platform: str, body: ConnectBody, uid: int = Depends(current_user)):
    pw = body.password.get_secret_value()
    asyncio.create_task(wf.connect_account(uid, platform, body.login_url, body.username, pw, body.store_session))
    return {"status": "connecting", "hint": "Watch /me/notifications for OTP requests"}


@app.get("/me/platforms")
def platform_status(uid: int = Depends(current_user), db=Depends(db_dep)):
    creds = db.scalars(select(UserPlatformCredential).where(UserPlatformCredential.user_id == uid)).all()
    sess = {s.platform: s for s in db.scalars(select(UserPlatformSession).where(UserPlatformSession.user_id == uid))}
    return [{"platform": c.platform, "username": c.username,
             "session": sess[c.platform].status if c.platform in sess else "none",
             "expires_at": sess[c.platform].expires_at if c.platform in sess else None} for c in creds]


@app.delete("/me/platforms/{platform}")
def disconnect(platform: str, uid: int = Depends(current_user), db=Depends(db_dep)):
    delete_session(uid, platform)
    for c in db.scalars(select(UserPlatformCredential).where(UserPlatformCredential.user_id == uid,
                                                             UserPlatformCredential.platform == platform)):
        db.delete(c)
    db.commit()
    return {"status": "disconnected"}


@app.delete("/me/platforms/{platform}/session")
def delete_saved_session(platform: str, uid: int = Depends(current_user)):
    delete_session(uid, platform)
    return {"status": "deleted"}


class InputBody(BaseModel):
    value: SecretStr


@app.post("/me/input/{key}")
def provide_input(key: str, body: InputBody, uid: int = Depends(current_user)):
    """Supply OTP / verification input the automation is paused on."""
    if not broker.resolve(uid, key, body.value.get_secret_value()):
        raise HTTPException(404, "Nothing is waiting for this input")
    return {"status": "resumed"}


@app.get("/me/notifications")
def notifications(uid: int = Depends(current_user)):
    return {"waiting_for": broker.pending(uid), "items": broker.notifications.pop(uid, [])}


# ----------------------------------------------------------- memory
@app.get("/me/answers")
def list_answers(uid: int = Depends(current_user), db=Depends(db_dep)):
    return [{"id": r.id, "question": r.question, "category": r.category, "answer": r.answer,
             "source": r.source, "confirmed": r.confirmed, "reuse": r.reuse_permission,
             "updated_at": r.updated_at} for r in ApplicationMemory(db, uid).list()]


class AnswerEdit(BaseModel):
    answer: str
    reuse_permission: str | None = None


@app.put("/me/answers/{answer_id}")
def edit_answer(answer_id: int, body: AnswerEdit, uid: int = Depends(current_user), db=Depends(db_dep)):
    guard(ApplicationMemory(db, uid).update, answer_id, body.answer, body.reuse_permission)
    return {"status": "updated"}


@app.delete("/me/answers/{answer_id}")
def delete_answer(answer_id: int, uid: int = Depends(current_user), db=Depends(db_dep)):
    ApplicationMemory(db, uid).delete(answer_id)
    return {"status": "deleted"}


# ----------------------------------------------------------- applications
class JobIn(BaseModel):
    company: str
    title: str
    location: str | None = None
    url: str
    match_score: float | None = None
    resume_path: str | None = None


@app.post("/me/applications")
def create_application(body: JobIn, uid: int = Depends(current_user), db=Depends(db_dep)):
    job = wf.upsert_job(db, company=body.company, title=body.title, location=body.location, url=body.url,
                        match_score=body.match_score)
    a = guard(wf.queue_application, db, uid, job.id, body.resume_path)
    return {"id": a.id, "status": a.status.value}


@app.post("/me/applications/{app_id}/prepare")
async def prepare(app_id: int, uid: int = Depends(current_user)):
    try:
        return {"status": (await wf.prepare(app_id, uid)).value}
    except wf.WorkflowError as e:
        raise HTTPException(400, str(e))


@app.get("/me/applications/{app_id}/questions")
def pending_questions(app_id: int, uid: int = Depends(current_user), db=Depends(db_dep)):
    return guard(wf._get, db, app_id, uid).pending_questions


@app.post("/me/applications/{app_id}/answers")
def submit_answers(app_id: int, answers: dict[str, dict], uid: int = Depends(current_user), db=Depends(db_dep)):
    a = guard(wf.answer_questions, db, app_id, uid, answers)
    return {"status": a.status.value, "remaining": a.pending_questions}


class AppEdit(BaseModel):
    resume_path: str | None = None
    cover_letter: str | None = None
    values: dict[str, str] | None = None


@app.patch("/me/applications/{app_id}")
def edit_application(app_id: int, body: AppEdit, uid: int = Depends(current_user), db=Depends(db_dep)):
    a = guard(wf._get, db, app_id, uid)
    if a.status in (wf.AppStatus.SUBMITTING, wf.AppStatus.SUBMITTED):
        raise HTTPException(400, "Application already submitted")
    if body.resume_path is not None:
        a.resume_path = body.resume_path
    if body.cover_letter is not None:
        a.cover_letter = body.cover_letter
    if body.values:
        a.filled_values = {**(a.filled_values or {}), **body.values}
    if a.status == wf.AppStatus.APPROVED:
        a.status = wf.AppStatus.AWAITING_REVIEW  # any edit invalidates approval
    db.commit()
    return {"status": a.status.value}


@app.get("/me/applications/{app_id}/review")
def review(app_id: int, uid: int = Depends(current_user), db=Depends(db_dep)):
    return guard(wf.build_review, db, app_id, uid)


class Decision(BaseModel):
    decision: str      # approve | draft | cancel
    snapshot_hash: str


@app.post("/me/applications/{app_id}/decision")
def decision(app_id: int, body: Decision, uid: int = Depends(current_user), db=Depends(db_dep)):
    a = guard(wf.decide, db, app_id, uid, body.decision, body.snapshot_hash)
    return {"status": a.status.value}


@app.post("/me/applications/{app_id}/submit")
async def submit(app_id: int, uid: int = Depends(current_user)):
    try:
        return {"status": (await wf.submit(app_id, uid)).value}
    except wf.WorkflowError as e:
        raise HTTPException(400, str(e))


@app.get("/me/applications")
def list_apps(uid: int = Depends(current_user), db=Depends(db_dep)):
    return [{"id": a.id, "company": a.job.company, "title": a.job.title, "status": a.status.value,
             "location": a.job.location, "url": a.job.url, "platform": a.job.platform,
             "pending": len(a.pending_questions or []), "updated_at": a.updated_at,
             "confirmation": a.confirmation_ref, "submitted_at": a.submitted_at, "failure": a.failure_reason}
            for a in db.scalars(select(Application).where(Application.user_id == uid))]


STATIC = Path(__file__).parent / "static"


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(STATIC / "sw.js", media_type="text/javascript")


@app.get("/icon.svg", include_in_schema=False)
def icon():
    return FileResponse(STATIC / "icon.svg", media_type="image/svg+xml")


@app.get("/healthz", include_in_schema=False)
def health():
    return {"ok": True}
