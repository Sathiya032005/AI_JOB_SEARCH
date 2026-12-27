"""A preparation plan for one job: learn what is missing, tailor the resume, practise aptitude and rehearse the interview."""
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from ..career import coach
from ..models import Application, CareerDocument, InterviewSession, JobMatch, PracticeRound, User
from . import roadmaps

WEIGHTS = {"learn": 25, "resume": 25, "aptitude": 20, "interview": 30}
GOOD_APTITUDE, GOOD_INTERVIEW = 75, 70  # percent that counts as fully prepared
RECENT = timedelta(days=45)
NOTE = "This shows how much of your preparation is done. It does not predict whether you will be hired."


def _learn(uid: int, match: JobMatch, profile: dict) -> tuple[int | None, dict]:
    """None when the advert gives nothing to compare, so the step can't add to the total."""
    raw = match.job.raw or {}
    kws = sorted(coach._job_keywords(match.job.title, raw.get("description") or "", raw.get("tags")), key=lambda k: k[1] != "high")
    names = list(dict.fromkeys([k for k, _ in kws] + list(match.missing or [])))
    plan = roadmaps.for_job(uid, match.job.title, [k for k in names if not coach._has(profile, k)])
    skills = plan["skills"]
    if not skills:
        text = "Your profile shows every skill we found in the advert." if names else "The advert names no skills we know, so there is nothing to compare."
        return 100 if names else None, {**plan, "status": text}
    points = sum({"done": 1, "learning": 0.5}.get(s["status"], 0) for s in skills)
    done = sum(s["status"] == "done" for s in skills)
    return round(100 * points / len(skills)), {**plan, "status": f"{done} of {len(skills)} missing skills learned"}


def _resume(uid: int, job_id: int) -> tuple[int, dict]:
    docs = list(CareerDocument.objects.filter(user_id=uid, job_id=job_id, kind="resume").defer("content").order_by("-updated_at"))
    best = next((d for d in docs if d.approved_at), docs[0] if docs else None)
    if best is None:
        return 0, {"document_id": None, "status": "No resume for this job yet"}
    return (100, {"document_id": best.id, "status": "Tailored and approved"}) if best.approved_at else (50, {"document_id": best.id, "status": "Draft made. Read it and approve it."})


def _aptitude(uid: int) -> tuple[int, dict]:
    rows = PracticeRound.objects.filter(user_id=uid, kind__in=("aptitude", "gym"), finished_at__gte=timezone.now() - RECENT).values_list("correct", "answers")
    best = max((round(100 * c / len(a)) for c, a in rows if len(a) >= 5), default=None)
    if best is None:
        return 0, {"best": None, "status": f"No round in the last {RECENT.days} days"}
    return min(100, round(100 * best / GOOD_APTITUDE)), {"best": best, "status": f"Best round: {best}%. Aim for {GOOD_APTITUDE}%."}


def _interview(uid: int, job_id: int) -> tuple[int, dict]:
    here = other = None
    for s in InterviewSession.objects.filter(user_id=uid, finished_at__gte=timezone.now() - RECENT).order_by("-id")[:60]:
        if len(s.answers) < 3:
            continue
        score = round(sum(a["feedback"]["score"] for a in s.answers) / len(s.questions))  # skipped questions count as 0
        if s.job_id == job_id:
            here = max(here or 0, score)
        else:
            other = max(other or 0, score)
    if here is not None:
        return min(100, round(100 * here / GOOD_INTERVIEW)), {"best": here, "status": f"Best practice for this job: {here}. Aim for {GOOD_INTERVIEW}."}
    if other is not None:  # general practice helps, but doesn't replace practice for this job
        return min(50, round(50 * other / GOOD_INTERVIEW)), {"best": other, "status": "You practised for other jobs. Now practise for this one."}
    return 0, {"best": None, "status": "No practice interview for this job yet"}


def plan(uid: int, match_id: int) -> dict | None:
    match = JobMatch.objects.select_related("job").filter(pk=match_id, user_id=uid).first()
    if match is None:
        return None
    profile = User.objects.values_list("profile", flat=True).get(pk=uid) or {}
    parts = {"learn": _learn(uid, match, profile), "resume": _resume(uid, match.job_id), "aptitude": _aptitude(uid), "interview": _interview(uid, match.job_id)}
    titles = {"learn": "Learn what is missing", "resume": "Tailor your resume", "aptitude": "Practise aptitude", "interview": "Rehearse the interview"}
    steps = [{"key": k, "title": titles[k], "weight": WEIGHTS[k], "percent": p, "done": p == 100, **extra} for k, (p, extra) in parts.items()]
    counted = [s for s in steps if s["percent"] is not None]
    whole = sum(s["weight"] for s in counted)
    total = round(sum(s["weight"] * s["percent"] for s in counted) / whole)
    for s in steps:
        s["weight"] = round(100 * s["weight"] / whole) if s in counted else 0
    app = Application.objects.filter(user_id=uid, job_id=match.job_id).first()
    # What gives the most for the job soonest: the resume is needed to apply, the rest can go on afterwards.
    order = ("resume", "interview", "aptitude", "learn")
    first = next((k for k in order if parts[k][0] is not None and parts[k][0] < 100), None)
    return {"job": {"match_id": match.id, "title": match.job.title, "company": match.job.company, "url": (match.job.raw or {}).get("url") or match.job.url, "score": match.score},
            "ready": total, "steps": steps, "next": first, "stage": app.stage if app else None, "note": NOTE}
