"""Job list filtering and the statistics shown on the dashboard."""
from __future__ import annotations

from collections import Counter
from datetime import timedelta

from django.utils import timezone

from ..models import Application, AppStatus, JobMatch
from .matching import category

SORTS = ("score", "newest", "salary", "company")
MATCH_STATUSES = ("new", "saved", "applied", "hidden")
RESPONDED = {"responded", "replied", "interview", "interviewing", "offer", "rejected"}
# Stages the user sets in the tracker.
STAGE_BEFORE = {"saved", "shortlisted", "resume_ready"}
STAGE_RESPONDED = {"assessment", "interview_scheduled", "interview_completed", "offer", "rejected"}
DONE = {AppStatus.SUBMITTED, AppStatus.ASSISTED}
WEEKS = 12


def _flag(value: str | None) -> bool | None:
    if value in (None, ""):
        return None
    low = value.strip().lower()
    if low in ("1", "true", "yes", "on"):
        return True
    if low in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"Not a true/false value: {value}")


def _int(value: str | None, name: str, lo: int = 0, hi: int = 10**9) -> int | None:
    if value in (None, ""):
        return None
    try:
        n = int(value)
    except ValueError:
        raise ValueError(f"{name} must be a whole number") from None
    return max(lo, min(hi, n))


def serialize_match(m: JobMatch) -> dict:
    raw = m.job.raw or {}
    loc = m.job.location or ""
    remote = raw["remote"] if "remote" in raw else "remote" in loc.lower()
    return {"id": m.id, "score": m.score, "matched": m.matched, "missing": m.missing, "note": m.note,
            "status": m.status, "company": m.job.company, "title": m.job.title, "location": m.job.location,
            "url": raw.get("url") or m.job.url, "platform": m.job.platform, "source": raw.get("source"),
            "posted": raw.get("posted"), "salary": raw.get("salary"), "remote": bool(remote),
            "job_type": raw.get("job_type") or "", "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"), "salary_currency": raw.get("salary_currency") or "",
            "tags": raw.get("tags") or [], "found_at": m.found_at,
            "first_seen": m.first_seen, "category": category(m.score), "details": m.details or {},
            "work_mode": raw.get("work_mode") or ("remote" if remote else ""), "level": raw.get("level") or "", "visa": raw.get("visa") or "",
            "salary_month_min": round(raw["salary_min"] / 12) if raw.get("salary_min") else None,
            "salary_month_max": round(raw["salary_max"] / 12) if raw.get("salary_max") else None}


def match_list(rows, params) -> list[dict]:
    """Filter and sort a user's matches. params is a request.GET-like mapping."""
    get = params.get
    items = [serialize_match(m) for m in rows]

    q = (get("q") or "").strip().lower()
    if q:
        terms = q.split()
        items = [i for i in items if all(t in " ".join([i["title"], i["company"], i["location"] or "",
                                                         " ".join(i["matched"]), " ".join(i["tags"])]).lower()
                                         for t in terms)]
    if (lo := _int(get("min_score"), "min_score", 0, 100)) is not None:
        items = [i for i in items if i["score"] >= lo]
    if (remote := _flag(get("remote"))) is not None:
        items = [i for i in items if i["remote"] is remote]
    if platform := (get("platform") or "").strip().lower():
        items = [i for i in items if (i["platform"] or "").lower() == platform]
    if source := (get("source") or "").strip().lower():
        items = [i for i in items if (i["source"] or "").lower() == source]
    if status := (get("status") or "").strip().lower():
        if status not in MATCH_STATUSES:
            raise ValueError(f"status must be one of: {', '.join(MATCH_STATUSES)}")
        items = [i for i in items if i["status"] == status]

    for name in ("level", "job_type", "work_mode", "visa"):
        if want := (get(name) or "").strip().lower():
            items = [i for i in items if i[name] == want]
    if where := (get("location") or "").strip().lower():
        items = [i for i in items if where in (i["location"] or "").lower()]
    if skill := (get("skill") or "").strip().lower():
        items = [i for i in items if skill in {s.lower() for s in i["matched"] + i["missing"]}]
    if pay := _int(get("min_salary"), "min_salary"):
        currency = (get("currency") or "").strip().upper()
        items = [i for i in items if (i["salary_max"] or 0) >= pay and (not currency or i["salary_currency"] == currency)]
    if days := _int(get("posted_days"), "posted_days", 1, 365):
        since = (timezone.localdate() - timedelta(days=days)).isoformat()
        items = [i for i in items if (i["posted"] or "")[:10] >= since]

    sort = (get("sort") or "score").strip().lower()
    if sort not in SORTS:
        raise ValueError(f"sort must be one of: {', '.join(SORTS)}")
    if sort == "score":
        items.sort(key=lambda i: (-i["score"], i["id"]))
    elif sort == "newest":
        items.sort(key=lambda i: (i["posted"] or "", i["score"]), reverse=True)
    elif sort == "salary":
        items.sort(key=lambda i: (i["salary_max"] is not None, i["salary_max"] or 0, i["score"]), reverse=True)
    else:
        items.sort(key=lambda i: (i["company"].lower(), -i["score"]))

    offset = _int(get("offset"), "offset") or 0
    limit = _int(get("limit"), "limit", 1, 500)
    return items[offset:offset + limit] if limit else items[offset:]


def _week_start(dt):
    d = timezone.localtime(dt).date() if timezone.is_aware(dt) else dt.date()
    return d - timedelta(days=d.weekday())


def _charts(matches: list[JobMatch]) -> dict:
    """Counts over the user's current matches, for the dashboard charts."""
    top = lambda c, n=8: [{"name": k, "count": v} for k, v in c.most_common(n)]
    raw = [m.job.raw or {} for m in matches]
    pay: dict[str, list[int]] = {}
    for r in raw:
        if r.get("salary_max") and r.get("salary_currency"):
            pay.setdefault(r["salary_currency"], []).append(r["salary_max"])
    return {
        "found_by_date": [{"date": d.isoformat(), "count": n} for d, n in
                          sorted(Counter(timezone.localtime(m.first_seen).date() for m in matches).items())][-30:],
        "locations": top(Counter("Remote" if r.get("remote") else (m.job.location or "Not stated").split(",")[0].strip()
                                 for m, r in zip(matches, raw))),
        "levels": top(Counter(r.get("level") or "not stated" for r in raw)),
        "sources": top(Counter(r.get("source") or "unknown" for r in raw)),
        "skills": top(Counter(s for m in matches for s in [*(m.matched or []), *(m.missing or [])]), 12),
        "salaries": [{"currency": c, "count": len(v), "low": min(v), "median": sorted(v)[len(v) // 2], "high": max(v)}
                     for c, v in pay.items()],
    }


def compute_stats(uid: int, now=None) -> dict:
    now = now or timezone.now()
    apps = list(Application.objects.filter(user_id=uid).only("status", "stage", "submitted_at", "updated_at"))
    matches = list(JobMatch.objects.filter(user_id=uid).only("score", "matched", "missing", "status", "first_seen", "job__location", "job__raw")
                   .select_related("job"))

    funnel = Counter(a.status for a in apps)
    total = len(apps)
    stages = Counter(a.stage for a in apps)
    heard = lambda a: a.status in RESPONDED or a.stage in STAGE_RESPONDED
    responded = sum(map(heard, apps))
    submitted = sum(not heard(a) and (a.status in DONE or a.stage == "applied") for a in apps)
    idle = {AppStatus.CANCELLED, AppStatus.QUEUED}
    attempted = sum(a.status not in idle and not (a.status == AppStatus.MANUAL and a.stage in STAGE_BEFORE) for a in apps)

    this_week = _week_start(now)
    weeks = {this_week - timedelta(weeks=i): 0 for i in range(WEEKS - 1, -1, -1)}
    for a in apps:
        if a.status in DONE or a.submitted_at:
            wk = _week_start(a.submitted_at or a.updated_at)
            if wk in weeks:
                weeks[wk] += 1

    visible = [m for m in matches if m.status != "hidden"]
    missing = Counter(s for m in visible for s in (m.missing or []))
    return {
        "applications": {"total": total, "by_status": dict(funnel), "by_stage": dict(stages), "submitted": submitted},
        "totals": {"saved": sum(m.status == "saved" for m in matches),
                   "interviews": stages["interview_scheduled"] + stages["interview_completed"], "offers": stages["offer"],
                   "new_today": sum(timezone.localtime(m.first_seen).date() == timezone.localtime(now).date() for m in matches)},
        "funnel": {"found": len(matches), "applied_marked": sum(m.status == "applied" for m in matches),
                   "queued": total, "submitted": submitted + responded, "responded": responded},
        "per_week": [{"week_start": d.isoformat(), "applications": n} for d, n in weeks.items()],
        "matches": {"total": len(matches), "by_status": dict(Counter(m.status for m in matches)),
                    "avg_score": round(sum(m.score for m in visible) / len(visible), 1) if visible else None,
                    "strong": sum(m.score >= 70 for m in visible)},
        "charts": _charts(visible),
        "top_missing_skills": [{"skill": s, "count": n} for s, n in missing.most_common(10)],
        # Share of sent applications the user marked as answered (reply, interview, offer or rejection).
        "response_rate": round(responded / (submitted + responded), 3) if submitted + responded else None,
        # Share of started applications that went all the way through.
        "completion_rate": round((submitted + responded) / attempted, 3) if attempted else None,
    }
