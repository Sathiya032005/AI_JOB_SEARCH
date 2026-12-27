"""Scheduled work for users who turned it on: search, company checks, reminders, briefing and weekly report.

It only reads job sources and writes to the user's inbox. It never applies, submits or sends anything to an employer.
Work is claimed by inserting an AutomationRun, so several processes can run this at the same time."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import threading
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import IntegrityError, close_old_connections, connection, transaction
from django.db.models import Q
from django.utils import timezone

from ..jobs import companies, employers, jobsearch
from ..models import Application, ApplicationStageHistory, AutomationRun, CompanyFollow, JobMatch, Stage, UserSettings
from . import notify

log = logging.getLogger("jobagent.automation")

DEFAULTS = {"enabled": False, "hour": 8, "timezone": "Asia/Kolkata", "daily_search": True, "briefing": True,
            "weekly_report": True, "follow_ups": True, "watch_companies": True, "min_score": 60, "email": False,
            "telegram_chat_id": ""}
TICK_SECONDS = 300
ATTEMPTS = 3                              # tries per task and period
RETRY_FAILED = timedelta(minutes=30)
RETRY_STUCK = timedelta(hours=1)          # still "Running" after this long means the process died
REMIND_BEFORE = timedelta(hours=24)
MISSED = timedelta(days=7)                # follow-ups older than this are not brought up again
LABELS = {"daily_search": "Daily search", "companies": "Company check", "reminders": "Reminders",
          "briefing": "Morning briefing", "weekly_report": "Weekly report"}
CLOSED = {Stage.REJECTED, Stage.WITHDRAWN, Stage.ARCHIVED}
WAITING = {Stage.APPLIED, Stage.ASSESSMENT, Stage.INTERVIEW_SCHEDULED, Stage.INTERVIEW_COMPLETED}


class TaskError(Exception):
    """A task could not finish. The message is safe to show."""


def config(data: dict | None) -> dict:
    """Automation options from UserSettings.data, with defaults."""
    saved = (data or {}).get("automation")
    return {**DEFAULTS, **{k: v for k, v in (saved if isinstance(saved, dict) else {}).items() if k in DEFAULTS}}


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError):  # unknown name, path tricks, or no time zone data on this computer
        raise ValueError(f"Unknown time zone: {name}") from None


# ------------------------------------------------------------------ tasks
def search_done(uid: int, cfg: dict, stored: dict | None, sources: list[dict]) -> str:
    """Report a finished search in the inbox."""
    if sources and not any(s["ok"] for s in sources):
        raise TaskError("No job source answered")
    ids = (stored or {}).get("new") or []
    good = list(JobMatch.objects.filter(user_id=uid, id__in=ids, score__gte=cfg["min_score"]).select_related("job")
                .defer("job__raw").order_by("-score", "id"))
    if good:
        lines = [f"{m.score}: {m.job.title} at {m.job.company}" for m in good[:5]]
        notify.add(uid, "new_jobs", f"{len(good)} new {'job matches' if len(good) == 1 else 'jobs match'} your profile",
                   "\n".join(lines), "jobs")
    return f"{len(ids)} new jobs, {len(good)} with a score of {cfg['min_score']} or more"


def daily_search(uid: int, cfg: dict, now: datetime) -> str:
    from ..api import views
    try:
        candidate, prefs = views._candidate(uid)
    except views.ApiError as e:
        return f"Skipped. {e.detail}"
    out = asyncio.run(jobsearch.search(candidate, prefs, employer_jobs=True))
    out["results"] = views.rescore(candidate, out["results"])
    close_old_connections()
    return search_done(uid, cfg, views._store_matches(uid, out), out["sources"])


def check_companies(uid: int, cfg: dict, now: datetime) -> str:
    follows = [c for c in CompanyFollow.objects.filter(user_id=uid).defer("openings").order_by("id")
               if companies.board_of(c.careers_url)]
    news, failed = [], 0
    for c in follows:
        try:
            found = companies.fetch_openings(*companies.board_of(c.careers_url))
            saved = companies.store_openings(uid, c.id, c.careers_url, found)
        except Exception as e:  # noqa: BLE001 - one company must not stop the others
            log.warning("company check failed: %s", type(e).__name__)
            failed += 1
            continue
        if saved and (count := companies.serialize(saved)["new_count"]):
            news.append((saved, count))
    if follows and failed == len(follows):
        raise TaskError("No company job board answered")
    if news:
        total = sum(n for _, n in news)
        lines = [f"{c.name}: {n} new. " + "; ".join(o["title"] for o in companies.shown_openings(c, 3) if o["new"]) for c, n in news]
        notify.add(uid, "company_openings", f"{total} new opening{'s' * (total != 1)} at companies you follow",
                   "\n".join(lines), "companies")
    return f"Checked {len(follows) - failed} companies, {sum(n for _, n in news)} new openings" + (f", {failed} failed" if failed else "")


def _when(dt: datetime, zi: ZoneInfo) -> str:
    return dt.astimezone(zi).strftime("%d %b %Y, %H:%M")


def remind(uid: int, cfg: dict, now: datetime) -> int:
    """Follow-ups and interviews in the next 24 hours, each announced once per date the user sets."""
    zi, soon = zone(cfg["timezone"]), now + REMIND_BEFORE
    apps = list(Application.objects.filter(user_id=uid).exclude(stage__in=CLOSED).filter(
        Q(interview_at__gt=now, interview_at__lte=soon) | Q(follow_up_at__gt=now - MISSED, follow_up_at__lte=soon))
        .select_related("job").defer("job__raw").order_by("id"))
    due = []
    for a in apps:
        if a.interview_at and now < a.interview_at <= soon:
            due.append(("interview", a, a.interview_at))
        if a.follow_up_at and now - MISSED < a.follow_up_at <= soon:
            due.append(("follow_up", a, a.follow_up_at))
    keys = [f"{a.id}:{int(at.timestamp())}" for _, a, at in due]
    done = set(AutomationRun.objects.filter(user_id=uid, task__in=("interview", "follow_up"), period__in=keys)
               .values_list("task", "period")) if due else set()
    sent = 0
    for (kind, a, at), key in zip(due, keys):
        if (kind, key) in done:
            continue
        if kind == "interview":
            title, page = f"Interview coming up: {a.job.title} at {a.job.company}", "interview"
            text = f"{_when(at, zi)} ({cfg['timezone']}). Practise in the interview coach before you go."
        else:
            title, page = f"Follow up: {a.job.title} at {a.job.company}", "tracker"
            text = f"Planned for {_when(at, zi)} ({cfg['timezone']}). A short, polite message is enough."
        try:
            with transaction.atomic():  # the claim and the inbox entry are saved together or not at all
                AutomationRun.objects.create(user_id=uid, task=kind, period=key, result="Reminder added")
                notify.add(uid, kind, title, text, page)
        except IntegrityError:
            continue  # another process was faster
        notify.deliver(uid, title, text, email=cfg["email"], telegram_chat_id=cfg["telegram_chat_id"])
        sent += 1
    return sent


# ----------------------------------------------------- briefing and report
def _missing(rows) -> list[str]:
    """Skills most asked for that the user lacks. Rows are (missing, details)."""
    counts = Counter(s for missing, details in rows for s in ((details or {}).get("missing_required") or missing or []))
    return [s for s, _ in counts.most_common(5)]


def briefing(uid: int, cfg: dict, now: datetime | None = None) -> dict:
    now = now or timezone.now()
    day_ago = now - timedelta(hours=24)
    matches = JobMatch.objects.filter(user_id=uid).exclude(status="hidden")
    best = matches.filter(status__in=("new", "saved"), score__gte=cfg["min_score"]).order_by("-score", "id")
    apps = list(Application.objects.filter(user_id=uid).exclude(stage__in=CLOSED).filter(
        Q(follow_up_at__lte=now + REMIND_BEFORE) | Q(interview_at__gt=now, interview_at__lte=now + timedelta(days=7)))
        .select_related("job").defer("job__raw"))
    follow_ups = sorted((a for a in apps if a.follow_up_at and a.follow_up_at <= now + REMIND_BEFORE), key=lambda a: a.follow_up_at)
    interviews = sorted((a for a in apps if a.interview_at and now < a.interview_at <= now + timedelta(days=7)),
                        key=lambda a: a.interview_at)
    checked = [companies.serialize(c) for c in CompanyFollow.objects.filter(user_id=uid, checked_at__gte=day_ago)
               .defer("openings").order_by("name")]

    def job(a: Application) -> dict:
        return {"application_id": a.id, "title": a.job.title, "company": a.job.company}

    return {
        "date": now.astimezone(zone(cfg["timezone"])).date().isoformat(),
        "new_jobs": matches.filter(first_seen__gt=day_ago).count(),
        "best": [{"match_id": i, "title": t, "company": c, "score": s}
                 for i, t, c, s in best.values_list("id", "job__title", "job__company", "score")[:5]],
        "follow_ups": [{**job(a), "due": a.follow_up_at} for a in follow_ups[:20]],
        "interviews": [{**job(a), "at": a.interview_at} for a in interviews[:20]],
        "companies": [{"name": c["name"], "new": c["new_count"]} for c in checked if c["new_count"]],
        "learn": _missing(best.values_list("missing", "details")[:50])[:3],
    }


def briefing_text(b: dict, zi: ZoneInfo) -> str:
    out = [f"New jobs since yesterday: {b['new_jobs']}"]
    if b["best"]:
        out += ["", "Best matches", *(f"{m['score']}: {m['title']} at {m['company']}" for m in b["best"])]
    if b["interviews"]:
        out += ["", "Interviews", *(f"{_when(i['at'], zi)}: {i['title']} at {i['company']}" for i in b["interviews"])]
    if b["follow_ups"]:
        out += ["", "Follow up", *(f"{f['title']} at {f['company']}" for f in b["follow_ups"])]
    if b["companies"]:
        out += ["", "Companies you follow", *(f"{c['name']}: {c['new']} new" for c in b["companies"])]
    if b["learn"]:
        out += ["", "Worth learning: " + ", ".join(b["learn"])]
    return "\n".join(out)


def weekly_report(uid: int, cfg: dict, now: datetime | None = None) -> dict:
    """The last 7 days, counted from stored matches and stage changes."""
    now = now or timezone.now()
    since, zi = now - timedelta(days=7), zone(cfg["timezone"])
    found = list(JobMatch.objects.filter(user_id=uid, first_seen__gt=since)
                 .values_list("score", "job__title", "missing", "details"))
    relevant = [r for r in found if r[0] >= cfg["min_score"]]
    reached: dict[str, set[int]] = {}
    for app_id, stage in ApplicationStageHistory.objects.filter(
            application__user_id=uid, created_at__gt=since).values_list("application_id", "to_stage"):
        reached.setdefault(stage, set()).add(app_id)
    apps = list(Application.objects.filter(user_id=uid).values_list("id", "stage", "submitted_at", "follow_up_at"))
    applied = reached.get(Stage.APPLIED, set()) | {i for i, _, sent, _ in apps if sent and sent > since}
    # An entry moved back by mistake or on purpose no longer counts as applied.
    applied &= {i for i, stage, sent, _ in apps if sent or stage in WAITING}
    pending = [(i, follow) for i, stage, _, follow in apps if stage in WAITING]
    out = {
        "from": since.astimezone(zi).date().isoformat(), "to": now.astimezone(zi).date().isoformat(),
        "discovered": len(found), "relevant": len(relevant), "saved": len(reached.get(Stage.SAVED, ())), "applied": len(applied),
        "interviews": len(reached.get(Stage.INTERVIEW_SCHEDULED, set()) | reached.get(Stage.INTERVIEW_COMPLETED, set())),
        "rejections": len(reached.get(Stage.REJECTED, ())), "offers": len(reached.get(Stage.OFFER, ())), "pending": len(pending),
        "best_categories": [{"name": n, "count": c} for n, c in
                            Counter(companies.job_category(r[1]) for r in relevant).most_common(5)],
        "missing_skills": _missing((r[2], r[3]) for r in relevant),
    }
    steps, unplanned = [], sum(follow is None for _, follow in pending)
    if not found:
        steps.append("Run a search. No new jobs were found this week.")
    elif relevant and not applied:
        steps.append(f"Apply to the strongest of your {len(relevant)} relevant jobs.")
    elif not relevant:
        steps.append("Check your target titles and location. None of the new jobs reached your minimum score.")
    if unplanned:
        steps.append(f"Set a follow-up date for {unplanned} application{'s' * (unplanned != 1)} still waiting for an answer.")
    if out["interviews"]:
        steps.append("Practise for your interviews in the interview coach.")
    if out["missing_skills"]:
        steps.append(f"Look into {out['missing_skills'][0]}. It is the skill your matches ask for most that is not in your profile.")
    return out | {"next_steps": steps or ["Keep going. Nothing needs your attention right now."]}


def weekly_text(r: dict) -> str:
    out = [f"{r['from']} to {r['to']}", f"Jobs found: {r['discovered']} ({r['relevant']} relevant)", f"Saved: {r['saved']}",
           f"Applied: {r['applied']}", f"Interviews: {r['interviews']}", f"Offers: {r['offers']}",
           f"Rejections: {r['rejections']}", f"Waiting for an answer: {r['pending']}"]
    if r["missing_skills"]:
        out.append("Skills to look into: " + ", ".join(r["missing_skills"]))
    return "\n".join([*out, "", "Next steps", *r["next_steps"]])


def compose(uid: int, cfg: dict, task: str, now: datetime) -> tuple[str, str]:
    """Title and text of the briefing or weekly report."""
    if task == "briefing":
        b = briefing(uid, cfg, now)
        return f"Your briefing for {b['date']}", briefing_text(b, zone(cfg["timezone"]))
    return "Your weekly job search report", weekly_text(weekly_report(uid, cfg, now))


def _message(task: str):
    def run(uid: int, cfg: dict, now: datetime) -> str:
        title, text = compose(uid, cfg, task, now)
        notify.add(uid, task, title, text, "dashboard")
        sent = notify.deliver(uid, title, text, email=cfg["email"], telegram_chat_id=cfg["telegram_chat_id"])
        return " and ".join(["Added to your inbox", *(f"sent by {s}" for s in sent)])
    return run


TASKS = {"daily_search": daily_search, "companies": check_companies, "briefing": _message("briefing"),
         "weekly_report": _message("weekly_report")}


# ----------------------------------------------------------------- claims
def _attempt(result: str) -> int:
    m = re.search(r"\(attempt (\d+)\)", result)
    return int(m.group(1)) if m else 1


def claim(uid: int, task: str, period: str) -> AutomationRun | None:
    """Take a task for a period, or None when it is done, running elsewhere or not due for another try."""
    now = timezone.now()
    try:
        with transaction.atomic():
            return AutomationRun.objects.create(user_id=uid, task=task, period=period, result="Running (attempt 1)", created_at=now)
    except IntegrityError:
        pass
    run = AutomationRun.objects.filter(user_id=uid, task=task, period=period).first()
    if run is None or not retry_due(run, now):
        return None
    stuck = run.result.startswith("Running")
    attempt = _attempt(run.result) + 1
    result = f"Running (attempt {attempt})" if attempt <= ATTEMPTS else f"Failed (attempt {ATTEMPTS}): stopped before it finished"
    # Matching the old values means only one process wins the retry.
    won = AutomationRun.objects.filter(pk=run.pk, result=run.result, created_at=run.created_at).update(result=result, created_at=now)
    if not won or (stuck and attempt > ATTEMPTS):
        if won:
            _tell_failure(uid, task, "it stopped before it finished")
        return None
    run.result, run.created_at = result, now
    return run


def retry_due(run: AutomationRun, now: datetime) -> bool:
    if run.result.startswith("Running"):
        return now - run.created_at > RETRY_STUCK
    return run.result.startswith("Failed") and _attempt(run.result) < ATTEMPTS and now - run.created_at > RETRY_FAILED


def _tell_failure(uid: int, task: str, reason: str) -> None:
    notify.add(uid, "automation_failed", f"{LABELS[task]} did not work today", f"Reason: {reason}. It will run again at the next "
               "planned time. You can also start it yourself.", "automation")


def run_claimed(run: AutomationRun, cfg: dict, now: datetime) -> str:
    """Do the work and record how it went. Never raises because of the task itself."""
    attempt = _attempt(run.result)
    try:
        result = TASKS[run.task](run.user_id, cfg, now)
    except Exception as e:  # noqa: BLE001 - recorded, and retried later
        reason = str(e) if isinstance(e, TaskError) else type(e).__name__  # other messages can hold URLs with keys
        log.warning("automation %s failed for user %s: %s", run.task, run.user_id, type(e).__name__)
        result = f"Failed (attempt {attempt}): {reason}"
        if attempt >= ATTEMPTS:
            _tell_failure(run.user_id, run.task, reason)
    AutomationRun.objects.filter(pk=run.pk).update(result=result[:500])
    return result


# -------------------------------------------------------------- scheduler
def plan(cfg: dict, local: datetime) -> list[tuple[str, str]]:
    """(task, period) pairs for this user's day, in order. Reminders keep their own claims."""
    day = local.date().isoformat()
    out = [("daily_search", day)] if cfg["daily_search"] else []
    out += [("companies", day)] if cfg["watch_companies"] else []
    out += [("reminders", day)] if cfg["follow_ups"] else []
    out += [("briefing", day)] if cfg["briefing"] else []
    if cfg["weekly_report"] and local.weekday() == 0:
        out.append(("weekly_report", local.strftime("%G-W%V")))
    return out


def run_user(uid: int, cfg: dict, now: datetime, runs: dict[tuple, AutomationRun]) -> int:
    done = 0
    for task, period in plan(cfg, now.astimezone(zone(cfg["timezone"]))):
        if task == "reminders":
            try:
                done += remind(uid, cfg, now)
            except Exception as e:  # noqa: BLE001 - the next tick tries again
                log.warning("automation reminders failed for user %s: %s", uid, type(e).__name__)
            continue
        known = runs.get((task, period))
        if known and not known.result.startswith("Running") and not retry_due(known, timezone.now()):
            continue
        run = claim(uid, task, period)
        if run:
            run_claimed(run, cfg, now)
            done += 1
        elif AutomationRun.objects.filter(user_id=uid, task=task, period=period, result__startswith="Running").exists():
            break  # another process is on it: the briefing has to wait for its results
    return done


def tick(now: datetime | None = None) -> int:
    """One pass over everyone who opted in. Returns how many pieces of work were done."""
    now = now or timezone.now()
    due = []
    for uid, data in UserSettings.objects.filter(data__automation__enabled=True).order_by("user_id").values_list("user_id", "data"):
        cfg = config(data)
        try:
            if now.astimezone(zone(cfg["timezone"])).hour >= cfg["hour"]:
                due.append((uid, cfg))
        except (ValueError, TypeError):
            log.warning("automation settings of user %s are not usable", uid)
    runs: dict[int, dict] = {}
    for r in AutomationRun.objects.filter(user_id__in=[uid for uid, _ in due], task__in=TASKS,
                                          created_at__gt=now - timedelta(days=8)):
        runs.setdefault(r.user_id, {})[(r.task, r.period)] = r
    done = 0
    for uid, cfg in due:
        try:
            close_old_connections()
            done += run_user(uid, cfg, now, runs.get(uid, {}))
        except Exception as e:  # noqa: BLE001 - one user must not stop the others
            log.warning("automation failed for user %s: %s", uid, type(e).__name__)
    return done


def run_forever(stop: threading.Event, interval: int = TICK_SECONDS, first_wait: int = 0) -> None:
    if stop.wait(first_wait):
        return
    while True:
        more = 0
        try:
            tick()
            more = employers.refresh()
        except Exception as e:  # noqa: BLE001 - e.g. the database is restarting
            log.warning("automation pass failed: %s", type(e).__name__)
        finally:
            connection.close()  # don't hold a connection while waiting
        if stop.wait(5 if more == employers.BATCH else interval):  # the first day has every board to read
            return


_thread: threading.Thread | None = None
_start_lock = threading.Lock()


def start() -> threading.Thread | None:
    """Start the scheduler thread once per process. None when JOBAGENT_SCHEDULER=0."""
    global _thread
    if os.getenv("JOBAGENT_SCHEDULER", "1").strip() == "0":
        return None
    with _start_lock:
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=run_forever, args=(threading.Event(),), kwargs={"first_wait": 120},  # let the first pages load first
                                       name="jobpilot-automation", daemon=True)
            _thread.start()
        return _thread


def last_runs(uid: int) -> list[dict]:
    return [{"task": t, "period": p, "result": r, "created_at": at} for t, p, r, at in
            AutomationRun.objects.filter(user_id=uid).order_by("-created_at", "-id").values_list("task", "period", "result", "created_at")[:10]]
