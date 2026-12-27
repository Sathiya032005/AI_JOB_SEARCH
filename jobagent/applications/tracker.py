"""The user's own view of each application: stage, notes, dates and history.

Stage is separate from Application.status, which belongs to the form automation."""
from __future__ import annotations

import csv
import io

from django.db import transaction
from django.utils import timezone

from ..models import Application, ApplicationStageHistory, AppStatus, AuditLog, CareerDocument, JobMatch, Stage

LABELS = {"saved": "Saved", "shortlisted": "Shortlisted", "resume_ready": "Resume ready", "in_progress": "In progress",
          "applied": "Applied", "assessment": "Assessment", "interview_scheduled": "Interview scheduled",
          "interview_completed": "Interview completed", "offer": "Offer received", "rejected": "Rejected",
          "withdrawn": "Withdrawn", "archived": "Archived"}
BEFORE = {"saved", "shortlisted", "resume_ready"}
RESPONDED = {"assessment", "interview_scheduled", "interview_completed", "offer", "rejected"}
SENT = RESPONDED | {"applied"}


def audit(uid: int, action: str, detail: str = "") -> None:
    AuditLog.objects.create(user_id=uid, action=action, detail=detail[:500])


def set_stage(app: Application, stage: str, note: str = "") -> bool:
    """Change and save the stage, with a history row. Returns False when it is already there."""
    if stage not in LABELS:
        raise ValueError(f"Stage must be one of: {', '.join(LABELS)}")
    if app.stage == stage:
        return False
    old, app.stage = app.stage, stage
    fields = ["stage", "updated_at"]
    if stage in SENT and not app.submitted_at:
        app.submitted_at = timezone.now()
        fields.append("submitted_at")
    app.save(update_fields=fields)
    ApplicationStageHistory.objects.create(application=app, from_stage=old, to_stage=stage, note=note[:1000])
    return True


@transaction.atomic
def track_job(uid: int, job_id: int, stage: str, note: str = "") -> Application:
    """Put a job in the tracker, or move the entry it already has. One entry per job, always."""
    app, created = Application.objects.select_for_update().get_or_create(
        user_id=uid, job_id=job_id, defaults={"status": AppStatus.MANUAL, "stage": stage})
    if created:
        if stage in SENT:
            app.submitted_at = timezone.now()
            app.save(update_fields=["submitted_at"])
        ApplicationStageHistory.objects.create(application=app, to_stage=stage, note=note)
    elif stage != "saved" or app.stage in ("withdrawn", "archived"):  # saving never moves an application backwards
        if not (stage == "applied" and app.stage in SENT):
            set_stage(app, stage, note)
    return app


@transaction.atomic
def match_status_changed(uid: int, match: JobMatch, status: str) -> None:
    old, match.status = match.status, status
    match.save(update_fields=["status"])
    if status in ("saved", "applied"):
        track_job(uid, match.job_id, status)
    elif status == "new" and old in ("saved", "applied"):  # undo, unless the entry has moved on or holds the user's notes
        app = Application.objects.filter(user_id=uid, job_id=match.job_id, status=AppStatus.MANUAL).first()
        if app and app.stage in ("saved", "applied"):
            if not (app.notes or app.recruiter or app.interview_at or app.follow_up_at):
                app.delete()
            elif app.stage == "applied":
                app.submitted_at = None
                app.save(update_fields=["submitted_at"])
                set_stage(app, "saved", "Marked as not applied")


def serialize(a: Application, letters: set[int] = frozenset()) -> dict:
    return {"id": a.id, "title": a.job.title, "company": a.job.company, "location": a.job.location,
            "url": (a.job.raw or {}).get("url") or a.job.url, "platform": a.job.platform, "status": a.status, "stage": a.stage,
            "notes": a.notes, "recruiter": a.recruiter, "interview_at": a.interview_at, "follow_up_at": a.follow_up_at,
            "applied_at": a.submitted_at, "updated_at": a.updated_at,
            "resume": a.resume_path.replace("\\", "/").rsplit("/", 1)[-1] if a.resume_path else None,
            "has_cover_letter": bool(a.cover_letter) or a.job_id in letters}


def rows(uid: int):
    return Application.objects.filter(user_id=uid).select_related("job").order_by("-updated_at")


def letter_jobs(uid: int) -> set[int]:
    return set(CareerDocument.objects.filter(user_id=uid, kind="cover_letter", job__isnull=False).values_list("job_id", flat=True))


def _cell(v) -> str:
    """Spreadsheets run cells that start with these characters as formulas; company names come from outside."""
    s = "" if v is None else v.strftime("%Y-%m-%d %H:%M") if hasattr(v, "strftime") else str(v)
    return "'" + s if s.lstrip()[:1] in ("=", "+", "-", "@") or s[:1] in ("\t", "\r") else s


def to_csv(uid: int) -> str:
    cols = ["company", "title", "location", "stage", "applied_at", "interview_at", "follow_up_at", "recruiter", "resume", "url", "notes"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([c.replace("_", " ").capitalize() for c in cols])
    for a in rows(uid):
        d = serialize(a)
        d["stage"] = LABELS.get(a.stage, a.stage)
        w.writerow([_cell(d[c]) for c in cols])
    return "\ufeff" + buf.getvalue()  # the BOM makes Excel read it as UTF-8


assert set(LABELS) == set(Stage.values)
