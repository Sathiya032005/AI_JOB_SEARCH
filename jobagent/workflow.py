"""Application workflow orchestrator.

Each step leaves the application in a persisted state. The browser is never kept
open across user interactions. Submission re-opens the page, re-fills the approved
values, re-validates, and only then clicks submit. This makes crash recovery trivial
and guarantees the submitted data is exactly what the user approved."""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .adapters import HumanActionRequired, LoginError, Mode, adapter_for
from .config import settings
from .db import (Application, ApplicationReviewRecord, AppStatus, Job, SessionLocal, User,
                 UserConsentRecord, UserPlatformCredential, utcnow)
from .forms import FieldSpec, apply_values, plan_fill, scan_form, validate_form
from .memory import SENSITIVE, ApplicationMemory, validate_answer
from .security import redact
from .sessions import broker, browsers, mark_expired, save_session_state

log = logging.getLogger("jobagent.workflow")


class WorkflowError(Exception):
    pass


# ----------------------------------------------------------------- accounts
async def connect_account(user_id: int, platform: str, login_url: str, username: str, password: str,
                          store_session: bool) -> str:
    """Log in with credentials the user typed. The password lives only in this call frame."""
    adapter = adapter_for(login_url)
    with SessionLocal() as db:
        db.add(UserConsentRecord(user_id=user_id, consent_type="store_session", scope=platform, granted=store_session))
        cred = db.scalars(select(UserPlatformCredential).where(
            UserPlatformCredential.user_id == user_id, UserPlatformCredential.platform == platform)).first()
        if cred is None:
            db.add(UserPlatformCredential(user_id=user_id, platform=platform, username=username))
        else:
            cred.username = username
        db.commit()
    ctx = await browsers.open_context(user_id, platform)
    try:
        page = await ctx.new_page()
        if adapter.login_url is None:
            await page.goto(login_url)

        async def ask_user(key, message):
            return await broker.request(user_id, f"{key}:{platform}", message)

        await adapter.login(page, username, password, ask_user)
        stored = await save_session_state(user_id, platform, ctx)
        broker.notify(user_id, "connected", f"Connected to {platform}.", platform=platform)
        return "connected" + ("" if stored else " (session not stored: no consent)")
    except HumanActionRequired as e:
        broker.notify(user_id, "human_action", str(e), platform=platform)
        return "human_action_required"
    except LoginError as e:
        broker.notify(user_id, "login_failed", str(e), platform=platform)
        return "login_failed"
    finally:
        del password
        await ctx.close()


# ----------------------------------------------------------------- queueing
def canonical_job_key(company: str, title: str, location: str | None, url: str) -> str:
    base = f"{company.strip().lower()}|{title.strip().lower()}|{(location or '').strip().lower()}"
    return hashlib.sha256(base.encode()).hexdigest()


def upsert_job(db, *, company, title, location, url, match_score=None, raw=None) -> Job:
    key = canonical_job_key(company, title, location, url)
    job = db.scalars(select(Job).where(Job.canonical_key == key)).first()
    if job is None:
        job = Job(canonical_key=key, company=company, title=title, location=location, url=url,
                  platform=adapter_for(url).name, match_score=match_score, raw=raw or {})
        db.add(job)
        db.commit()
    return job


def queue_application(db, user_id: int, job_id: int, resume_path: str | None) -> Application:
    existing = db.scalars(select(Application).where(Application.user_id == user_id,
                                                    Application.job_id == job_id)).first()
    if existing:
        if existing.status in (AppStatus.FAILED, AppStatus.NEEDS_ATTENTION):
            existing.status = AppStatus.QUEUED  # retry allowed after resolving issue
            db.commit()
            return existing
        raise WorkflowError(f"Already have application #{existing.id} for this job ({existing.status.value})")
    app = Application(user_id=user_id, job_id=job_id, resume_path=resume_path)
    db.add(app)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise WorkflowError("Duplicate application")
    return app


# ----------------------------------------------------------------- prepare
def _get(db, app_id: int, user_id: int) -> Application:
    app = db.get(Application, app_id)
    if app is None or app.user_id != user_id:  # strict per-user isolation
        raise WorkflowError("Application not found")
    return app


async def prepare(app_id: int, user_id: int) -> AppStatus:
    """Open the page, understand the form, fill known answers, queue missing ones."""
    with SessionLocal() as db:
        app = _get(db, app_id, user_id)
        user = db.get(User, user_id)
        job = app.job
        adapter = adapter_for(job.url)
        memory = ApplicationMemory(db, user_id)

        if adapter.mode == Mode.ASSISTED:
            # No automation on this site: prepare an answer sheet from memory instead.
            app.form_schema = []
            app.status = AppStatus.AWAITING_REVIEW
            db.commit()
            return app.status

        page = None
        try:
            ctx = await browsers.open_context(user_id, adapter.name)
        except Exception as e:
            log.exception("browser start failed")
            app.status, app.failure_reason = AppStatus.NEEDS_ATTENTION, "Could not start the browser engine: " + redact(str(e))[:300]
            db.commit()
            return app.status
        try:
            page = await ctx.new_page()
            if adapter.requires_login:
                await page.goto(job.url)
                if not await adapter.is_logged_in(page):
                    mark_expired(user_id, adapter.name)
                    app.status = AppStatus.AUTH_REQUIRED
                    db.commit()
                    return app.status
            await adapter.open_application(page, job.url)
            if not await adapter.is_job_active(page):
                app.status, app.failure_reason = AppStatus.NEEDS_ATTENTION, "Job is no longer active"
                db.commit()
                return app.status
            specs = await scan_form(page)
            values, pending = plan_fill(specs, user.profile or {}, memory)
            # Keep answers the user already gave for this application.
            values = {**values, **{k: v for k, v in (app.filled_values or {}).items()}}
            pending = [p for p in pending if p.field_id not in values]
            app.form_schema = [s.to_dict() for s in specs]
            app.filled_values = values
            app.pending_questions = [p.__dict__ for p in pending]
            if pending:
                app.status = AppStatus.AWAITING_ANSWERS
                broker.notify(user_id, "questions", f"{len(pending)} question(s) need your answer for "
                              f"{job.title} at {job.company}.", application_id=app.id)
            else:
                app.status = AppStatus.AWAITING_REVIEW
            db.commit()
            return app.status
        except HumanActionRequired as e:
            app.status, app.failure_reason = AppStatus.ASSISTED, str(e)
            db.commit()
            broker.notify(user_id, "human_action", str(e), application_id=app.id)
            return app.status
        except Exception as e:
            if page:
                await _debug_capture(page, app.id)
            app.status, app.failure_reason = AppStatus.NEEDS_ATTENTION, redact(str(e))[:500]
            db.commit()
            log.exception("prepare failed app=%s", app.id)
            return app.status
        finally:
            await ctx.close()


async def _debug_capture(page, app_id: int):
    """Troubleshooting screenshot kept in a private per-application dir, never in logs."""
    try:
        d = Path(settings.data_dir) / "debug" / str(app_id)
        d.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=str(d / f"{utcnow():%Y%m%dT%H%M%S}.png"))
    except Exception:
        pass


# ----------------------------------------------------------------- answers
def answer_questions(db, app_id: int, user_id: int, answers: dict[str, dict]) -> Application:
    """answers: {field_id: {"value": str, "save": bool}}. Validates, saves to memory, resumes."""
    app = _get(db, app_id, user_id)
    memory = ApplicationMemory(db, user_id)
    pending = {p["field_id"]: p for p in app.pending_questions}
    errors = {}
    values = dict(app.filled_values or {})
    for fid, a in answers.items():
        q = pending.get(fid)
        if q is None:
            continue
        val = str(a.get("value", "")).strip()
        if q["options"] and val not in q["options"]:
            errors[fid] = f"Choose one of: {', '.join(q['options'])}"
            continue
        if err := validate_answer(q["category"], val):
            errors[fid] = err
            continue
        values[fid] = val
        if a.get("save", True):
            memory.save(q["question"], val, category=q["category"], source="user_prompt", confirmed=True)
        pending.pop(fid)
    if errors:
        db.rollback()
        raise WorkflowError(json.dumps(errors))
    app.filled_values = values
    app.pending_questions = list(pending.values())
    if not app.pending_questions and app.status == AppStatus.AWAITING_ANSWERS:
        app.status = AppStatus.AWAITING_REVIEW
    db.commit()
    return app


# ----------------------------------------------------------------- review
def build_review(db, app_id: int, user_id: int) -> dict:
    app = _get(db, app_id, user_id)
    user, job = db.get(User, user_id), app.job
    p = user.profile or {}
    specs = [FieldSpec(**s) for s in app.form_schema]
    vals = app.filled_values or {}
    screening = [{"field_id": s.field_id, "question": s.label, "answer": vals.get(s.field_id),
                  "sensitive": s.sensitive, "required": s.required} for s in specs if s.kind != "file"]
    sal = next((vals.get(s.field_id) for s in specs if s.category == "expected_salary"), None)
    memo = {r.category: r.answer for r in ApplicationMemory(db, user_id).list() if r.confirmed}
    missing = [x["question"] for x in screening if x["required"] and not x["answer"]]
    resume_ok = bool(app.resume_path and Path(app.resume_path).is_file())
    needs_file = any(s.kind == "file" for s in specs)
    adapter = adapter_for(job.url)
    review = {
        "application_id": app.id,
        "mode": adapter.mode.value,
        "job": {"company": job.company, "title": job.title, "location": job.location, "url": job.url,
                "platform": job.platform},
        "personal": {k: p.get(k) for k in ("full_name", "email", "phone", "location")},
        "professional": {k: p.get(k) for k in ("education", "skills", "experience", "projects", "certifications")},
        "application": {
            "resume": app.resume_path, "cover_letter": app.cover_letter,
            "screening_answers": screening,
            "salary_expectation": sal or memo.get("expected_salary"),
            "notice_period": memo.get("notice_period"),
            "relocation": memo.get("relocation"),
        },
        "validation": {
            "missing_information": [q["question"] for q in app.pending_questions],
            "unanswered_mandatory": missing,
            "invalid_information": [],
            "resume_status": "attached" if resume_ok else ("missing" if needs_file else "not required"),
            "complete": not missing and not app.pending_questions and (resume_ok or not needs_file),
        },
        "controls": ["edit_information", "change_resume", "edit_answers", "save_draft", "approve_and_submit",
                     "cancel"],
    }
    review["snapshot_hash"] = _hash(review)
    return review


def _hash(review: dict) -> str:
    body = {k: v for k, v in review.items() if k != "snapshot_hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def decide(db, app_id: int, user_id: int, decision: str, snapshot_hash: str) -> Application:
    """decision: approve | draft | cancel. Approval binds to the exact reviewed snapshot."""
    app = _get(db, app_id, user_id)
    review = build_review(db, app_id, user_id)
    if decision == "approve":
        if app.status not in (AppStatus.AWAITING_REVIEW, AppStatus.DRAFT):
            raise WorkflowError(f"Cannot approve from state {app.status.value}")
        if snapshot_hash != review["snapshot_hash"]:
            raise WorkflowError("Application changed since you reviewed it; please review again")
        if not review["validation"]["complete"]:
            raise WorkflowError("Application is incomplete; resolve validation issues first")
        app.status = AppStatus.APPROVED
        db.add(UserConsentRecord(user_id=user_id, consent_type="submit_application", scope=str(app.id), granted=True))
    elif decision == "draft":
        app.status = AppStatus.DRAFT
    elif decision == "cancel":
        app.status = AppStatus.CANCELLED
    else:
        raise WorkflowError("Unknown decision")
    db.add(ApplicationReviewRecord(application_id=app.id, snapshot=review, decision=decision))
    db.commit()
    return app


def _remap(old_specs: list[dict], new_specs: list[FieldSpec], values: dict[str, str]) -> dict[str, str]:
    """Field ids are re-assigned on every scan; match the approved values by name+label."""
    key = lambda s: (s["name"], s["label"]) if isinstance(s, dict) else (s.name, s.label)
    old = {s["field_id"]: key(s) for s in old_specs}
    new = {key(s): s.field_id for s in new_specs}
    out = {}
    for fid, v in values.items():
        nf = new.get(old.get(fid))
        if nf is None:
            raise WorkflowError(f"Form changed since approval (field '{old.get(fid)}' missing); please review again")
        out[nf] = v
    return out


# ----------------------------------------------------------------- submit
async def submit(app_id: int, user_id: int) -> AppStatus:
    with SessionLocal() as db:
        app = _get(db, app_id, user_id)
        approved = db.scalars(select(ApplicationReviewRecord).where(
            ApplicationReviewRecord.application_id == app.id).order_by(ApplicationReviewRecord.id.desc())).first()
        if app.status != AppStatus.APPROVED or not approved or approved.decision != "approve":
            raise WorkflowError("Submission requires explicit user approval of the final review")
        job = app.job
        adapter = adapter_for(job.url)
        if adapter.mode == Mode.ASSISTED:
            app.status = AppStatus.ASSISTED
            db.commit()
            broker.notify(user_id, "assisted", f"{adapter.name} does not permit automated submission. Open "
                          f"{job.url} and submit using your prepared answers.", application_id=app.id)
            return app.status

        app.status = AppStatus.SUBMITTING
        db.commit()
        page = None
        try:
            ctx = await browsers.open_context(user_id, adapter.name)
        except Exception as e:
            log.exception("browser start failed")
            app.status, app.failure_reason = AppStatus.FAILED, "Could not start the browser engine: " + redact(str(e))[:300]
            db.commit()
            return app.status
        try:
            page = await ctx.new_page()
            await adapter.open_application(page, job.url)
            if not await adapter.is_job_active(page):
                raise WorkflowError("Job is no longer accepting applications")
            specs = await scan_form(page)
            values = _remap(app.form_schema, specs, app.filled_values or {})
            await apply_values(page, specs, values, app.resume_path)
            problems = await validate_form(page, specs)
            if problems:
                raise WorkflowError("Validation failed: " + "; ".join(problems))
            result = await adapter.submit(page)
            if not result.success:
                raise WorkflowError(result.reason or "Submission not confirmed")
            app.status, app.confirmation_ref, app.submitted_at = AppStatus.SUBMITTED, result.confirmation, utcnow()
            app.failure_reason = None
            db.commit()
            broker.notify(user_id, "submitted", f"Applied to {job.title} at {job.company}.", application_id=app.id,
                          confirmation=result.confirmation)
        except HumanActionRequired as e:
            app.status, app.failure_reason = AppStatus.NEEDS_ATTENTION, str(e)
            db.commit()
            broker.notify(user_id, "human_action", str(e), application_id=app.id)
        except Exception as e:
            if page:
                await _debug_capture(page, app.id)
            # Never claim success without confirmation.
            app.status, app.failure_reason = AppStatus.FAILED, redact(str(e))[:500]
            db.commit()
            broker.notify(user_id, "failed", f"Application to {job.company} failed: {app.failure_reason}",
                          application_id=app.id)
        finally:
            await ctx.close()
        return app.status
