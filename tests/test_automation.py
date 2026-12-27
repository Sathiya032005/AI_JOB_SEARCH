"""Scheduler, notifications, briefing, weekly report and inbox. No network, mail server or model."""
import logging
import threading
from datetime import datetime, timedelta
from datetime import timezone as tz

import httpx
import pytest
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.utils import timezone

from jobagent.api import automation_views
from jobagent.assist import ai
from jobagent.background import automation, notify
from jobagent.jobs import companies, jobsearch
from jobagent.jobs.matching import score_job
from jobagent.models import Application, ApplicationStageHistory, AutomationRun, CompanyFollow, Job, JobMatch, Notification, User, UserSettings
from jobagent.urls import urlpatterns as app_urls

urlpatterns = [*automation_views.urlpatterns, *app_urls]
pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]
JS = {"content_type": "application/json"}
PROFILE = {"job_titles": ["Robotics Engineer"], "skills": ["Python", "ROS"], "location": "Pune"}
MAIL_VARS = ("EMAIL_HOST", "EMAIL_PORT", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "EMAIL_USE_TLS", "DEFAULT_FROM_EMAIL", "DEFAULT_FROM",
             "TELEGRAM_BOT_TOKEN")


class Me:
    def __init__(self, email="asha@x.io", profile=PROFILE):
        self.c = Client()
        self.h = {"Authorization": "Bearer " + self.c.post("/auth/register", {"email": email, "password": "longenough1"}, **JS).json()["token"]}
        self.user = User.objects.get(email=email)
        if profile:
            self.put("/me/profile", profile)

    def get(self, url): return self.c.get(url, headers=self.h)
    def post(self, url, d=None): return self.c.post(url, d or {}, headers=self.h, **JS)
    def put(self, url, d): return self.c.put(url, d, headers=self.h, **JS)

    def on(self, **kw):
        r = self.put("/me/automation", {"enabled": True, "hour": 0, "timezone": "UTC", **kw})
        assert r.status_code == 200, r.content
        return self

    def job(self, n, title="Robotics Engineer", company=None):
        return Job.objects.create(canonical_key=f"{self.user.id}-{n}", company=company or f"Co{n}", title=title, url=f"https://e.com/{n}", platform="x")

    def match(self, n, score=80, **kw):
        return JobMatch.objects.create(user=self.user, job=self.job(n), score=score, matched=["ROS"], missing=["Docker"], **kw)

    def app(self, n, **kw):
        return Application.objects.create(user=self.user, job=self.job(n), status="manual", **kw)

    def runs(self, **kw): return list(AutomationRun.objects.filter(user=self.user, **kw).order_by("id"))
    def inbox(self, **kw): return list(Notification.objects.filter(user=self.user, **kw).order_by("id"))


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    # It would drop the connection that holds the test's transaction (Django's own test client avoids it the same way).
    monkeypatch.setattr(automation, "close_old_connections", lambda: None)
    for name in MAIL_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def web(monkeypatch):
    """A fake job search. web.jobs is what the sources return; web.ok whether they answered."""
    class Web:
        jobs, ok, calls = [], True, []
    Web.calls = []

    async def search(c, prefs, **kw):
        Web.calls.append(c)
        results = [(p, score_job(c, title=p.title, description=p.description, location=p.location, remote=p.remote)) for p in Web.jobs]
        return {"results": results, "sources": [{"name": "X", "ok": Web.ok, "count": len(results)}], "scanned": len(results)}
    monkeypatch.setattr(jobsearch, "search", search)
    Web.jobs = [jobsearch.Posting("X", "Robotics Engineer", "Acme", "https://acme.com/1", "Pune", "Python and ROS required", posted="2026-12-20"),
                jobsearch.Posting("X", "Chef", "Diner", "https://diner.com/1", "Pune", "Cooking")]
    return Web


def done(task, result="ok", log=None):
    def run(uid, cfg, now):
        if log is not None:
            log.append((uid, task))
        if isinstance(result, Exception):
            raise result
        return result
    return run


@pytest.fixture
def fake_tasks(monkeypatch):
    log = []
    for t in automation.TASKS:
        monkeypatch.setitem(automation.TASKS, t, done(t, log=log))
    return log


MONDAY = datetime(2026, 12, 21, 9, 0, tzinfo=tz.utc)
TUESDAY = MONDAY + timedelta(days=1)


# -------------------------------------------------------------- settings
def test_settings_are_off_by_default_and_validated():
    me = Me()
    s = me.get("/me/automation").json()
    assert s == {**automation.DEFAULTS, "email_available": False, "telegram_available": False, "last_runs": []}
    assert s["enabled"] is False and s["email"] is False
    for bad in ({"hour": 24}, {"hour": "8"}, {"enabled": "yes"}, {"min_score": 101}, {"telegram_chat_id": "@me"}, {"telegram_chat_id": "1/../x"}):
        assert me.put("/me/automation", bad).status_code == 422, bad
    for bad in ("Mars/Base", "../../etc/passwd", "", "/etc/localtime"):
        assert me.put("/me/automation", {"timezone": bad}).status_code == 400, bad
    UserSettings.objects.update_or_create(user=me.user, defaults={"data": {"ai": "off"}})
    me.put("/me/automation", {"enabled": True, "hour": 6})
    me.put("/me/automation", {"min_score": 70})
    data = UserSettings.objects.get(user=me.user).data
    assert data["ai"] == "off" and data["automation"]["enabled"] and data["automation"]["hour"] == 6 and data["automation"]["min_score"] == 70
    assert Client().get("/me/automation").status_code == 401


# ------------------------------------------------------------- scheduler
def test_nothing_runs_without_opt_in(fake_tasks):
    me = Me()
    assert automation.tick(MONDAY) == 0
    me.on()
    me.put("/me/automation", {"enabled": False})
    assert automation.tick(MONDAY) == 0 and fake_tasks == [] and AutomationRun.objects.count() == 0


def test_waits_for_the_users_own_hour(fake_tasks):
    me = Me().on(hour=8, timezone="Asia/Kolkata")
    assert automation.tick(datetime(2026, 12, 22, 2, 29, tzinfo=tz.utc)) == 0      # 07:59 in India
    assert automation.tick(datetime(2026, 12, 22, 2, 30, tzinfo=tz.utc)) == 3      # 08:00
    assert {r.period for r in me.runs()} == {"2026-12-22"}
    assert automation.tick(datetime(2026, 12, 22, 18, 40, tzinfo=tz.utc)) == 0     # already 23 December there, before 8
    assert automation.tick(datetime(2026, 12, 23, 3, 0, tzinfo=tz.utc)) == 3


def test_order_and_once_per_period(fake_tasks):
    me = Me().on()
    uid = me.user.id
    assert automation.tick(MONDAY) == 4
    assert fake_tasks == [(uid, "daily_search"), (uid, "companies"), (uid, "briefing"), (uid, "weekly_report")]
    assert automation.tick(MONDAY + timedelta(minutes=5)) == 0 and len(fake_tasks) == 4
    assert [r.period for r in me.runs(task="weekly_report")] == ["2026-W52"]
    assert automation.tick(TUESDAY) == 3  # the weekly report is for Mondays


def test_switched_off_parts_do_not_run(fake_tasks):
    me = Me().on(daily_search=False, watch_companies=False, weekly_report=False, follow_ups=False)
    me.app(1, stage="applied", follow_up_at=MONDAY)
    automation.tick(MONDAY)
    assert fake_tasks == [(me.user.id, "briefing")] and me.inbox() == []


def test_a_claim_has_one_winner():
    uid = Me().user.id
    assert automation.claim(uid, "briefing", "d1") and automation.claim(uid, "briefing", "d1") is None
    assert automation.claim(uid, "briefing", "d2") and automation.claim(uid, "daily_search", "d1")


@pytest.mark.django_db(transaction=True)
def test_a_claim_has_one_winner_across_connections():
    u = User.objects.create(email="race@x.io")
    barrier, won = threading.Barrier(6), []

    def go():
        try:
            barrier.wait()
            if automation.claim(u.id, "daily_search", "d1"):
                won.append(1)
        finally:
            connection.close()
    threads = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(won) == 1 and AutomationRun.objects.count() == 1


def test_failures_stay_contained(monkeypatch, fake_tasks):
    a, b = Me().on(), Me("b@x.io").on()

    def search(uid, cfg, now):
        if uid == a.user.id:
            raise RuntimeError("https://api.example.com?key=SECRET")
        return "ok"
    monkeypatch.setitem(automation.TASKS, "daily_search", search)
    automation.tick(TUESDAY)
    assert a.runs(task="daily_search")[0].result == "Failed (attempt 1): RuntimeError"  # and never the text
    assert a.runs(task="briefing")[0].result == "ok" and b.runs(task="daily_search")[0].result == "ok"

    real = automation.run_user
    monkeypatch.setattr(automation, "run_user", lambda uid, *x: 1 / 0 if uid == a.user.id else real(uid, *x))
    assert automation.tick(TUESDAY + timedelta(days=1)) == 3 and len(b.runs()) == 6


def test_unusable_saved_settings_do_not_stop_others(fake_tasks):
    bad, good = Me().on(), Me("b@x.io").on()
    UserSettings.objects.filter(user=bad.user).update(data={"automation": {"enabled": True, "timezone": "Nowhere", "hour": "x"}})
    assert automation.tick(TUESDAY) == 3 and good.runs() and not bad.runs()


def test_failed_run_is_retried_then_reported(monkeypatch, fake_tasks):
    me = Me().on()
    monkeypatch.setitem(automation.TASKS, "daily_search", done("daily_search", automation.TaskError("No job source answered")))
    automation.tick(TUESDAY)
    automation.tick(TUESDAY)  # not straight away
    assert me.runs(task="daily_search")[0].result == "Failed (attempt 1): No job source answered"
    for attempt in (2, 3):
        AutomationRun.objects.update(created_at=timezone.now() - timedelta(minutes=31))
        automation.tick(TUESDAY)
        assert me.runs(task="daily_search")[0].result.startswith(f"Failed (attempt {attempt})")
    AutomationRun.objects.update(created_at=timezone.now() - timedelta(minutes=31))
    assert automation.tick(TUESDAY) == 0
    told = me.inbox(kind="automation_failed")
    assert len(told) == 1 and "No job source answered" in told[0].body


def test_killed_run_is_picked_up_again(fake_tasks):
    me = Me().on()
    run = automation.claim(me.user.id, "daily_search", "2026-12-22")
    assert automation.tick(TUESDAY) == 0 and fake_tasks == []  # someone else is on it, and the briefing waits for the search
    AutomationRun.objects.filter(pk=run.pk).update(created_at=timezone.now() - timedelta(minutes=61))
    assert automation.tick(TUESDAY) == 3 and me.runs(task="daily_search")[0].result == "ok"
    AutomationRun.objects.filter(pk=run.pk).update(result="Running (attempt 3)", created_at=timezone.now() - timedelta(minutes=61))
    assert automation.tick(TUESDAY) == 0
    assert me.runs(task="daily_search")[0].result.startswith("Failed") and len(me.inbox(kind="automation_failed")) == 1


def test_idle_ticks_are_cheap(fake_tasks, django_assert_max_num_queries):
    for i in range(4):
        Me(f"u{i}@x.io").on(follow_ups=False)
    automation.tick(TUESDAY)
    with django_assert_max_num_queries(2):
        automation.tick(TUESDAY)


def test_start_is_opt_out_daemon_and_once(monkeypatch):
    monkeypatch.setattr(automation, "_thread", None)
    monkeypatch.setenv("JOBAGENT_SCHEDULER", "0")
    assert automation.start() is None
    monkeypatch.delenv("JOBAGENT_SCHEDULER")
    stop = threading.Event()
    monkeypatch.setattr(automation, "run_forever", lambda *a, **kw: stop.wait(10))
    t = automation.start()
    assert t.daemon and automation.start() is t
    stop.set()
    t.join(5)


def test_loop_survives_a_failing_pass(monkeypatch):
    calls, stop = [], threading.Event()

    def tick():
        calls.append(1)
        if len(calls) == 2:
            stop.set()
        raise RuntimeError("database is restarting")
    monkeypatch.setattr(automation, "tick", tick)
    monkeypatch.setattr(automation, "connection", type("C", (), {"close": staticmethod(lambda: None)}))
    automation.run_forever(stop, interval=0)
    assert len(calls) == 2


def test_command_once(fake_tasks, capsys):
    Me().on()
    call_command("automation", once=True)
    assert "Done: " in capsys.readouterr().out and fake_tasks


# ----------------------------------------------------------------- tasks
def test_daily_search_reports_only_new_good_jobs(web, monkeypatch):
    me = Me().on(briefing=False, weekly_report=False, min_score=50)
    monkeypatch.setattr(ai, "embed", lambda texts, **kw: None)
    automation.tick(TUESDAY)
    run = me.runs(task="daily_search")[0]
    assert run.result == "2 new jobs, 1 with a score of 50 or more"
    n = me.inbox(kind="new_jobs")
    assert len(n) == 1 and "Robotics Engineer at Acme" in n[0].body and "Chef" not in n[0].body and n[0].page == "jobs"
    automation.tick(TUESDAY + timedelta(days=1))
    assert me.runs(task="daily_search")[1].result.startswith("0 new jobs") and len(me.inbox(kind="new_jobs")) == 1
    assert Application.objects.count() == 0  # finding a job never applies to it


def test_briefing_counts_jobs_found_in_the_same_pass(web):
    me = Me().on(min_score=50)
    automation.tick()  # the search finishes after the pass started
    assert "New jobs since yesterday: 2" in me.inbox(kind="briefing")[0].body


def test_daily_search_outage_and_missing_profile(web):
    me, empty = Me().on(), Me("e@x.io", profile=None).on()
    web.ok, web.jobs = False, []
    automation.tick(TUESDAY)
    assert "No job source answered" in me.runs(task="daily_search")[0].result
    assert empty.runs(task="daily_search")[0].result.startswith("Skipped. Upload your resume") and len(web.calls) == 1


def test_stored_matches_may_be_none():
    me = Me()
    assert automation.search_done(me.user.id, automation.config({}), None, [{"ok": True}]).startswith("0 new jobs")


def test_company_check_notifies_and_isolates(monkeypatch):
    me = Me().on(daily_search=False, briefing=False)
    old = timezone.now() - timedelta(days=1)
    for name in ("Acme", "Broken"):
        CompanyFollow.objects.create(user=me.user, name=name, careers_url=f"https://jobs.lever.co/{name.lower()}", checked_at=old)
    CompanyFollow.objects.create(user=me.user, name="No board", careers_url="https://example.com")

    def fetch(kind, slug):
        if slug == "broken":
            raise companies.BoardError("no")
        return companies.Board([{"title": "ROS Engineer", "location": "", "url": "https://e.com/9", "posted": ""}], 1)
    monkeypatch.setattr(companies, "fetch_openings", fetch)
    automation.tick(TUESDAY)
    assert me.runs(task="companies")[0].result == "Checked 1 companies, 1 new openings, 1 failed"
    assert [n.title for n in me.inbox()] == ["1 new opening at companies you follow"] and "ROS Engineer" in me.inbox()[0].body


def test_reminders_once_per_date(fake_tasks):
    me = Me().on()
    a = me.app(1, stage="interview_scheduled", interview_at=TUESDAY + timedelta(hours=20))
    me.app(2, stage="applied", follow_up_at=TUESDAY - timedelta(days=1))
    me.app(3, stage="interview_scheduled", interview_at=TUESDAY + timedelta(hours=30))
    me.app(4, stage="rejected", follow_up_at=TUESDAY)
    me.app(5, stage="applied", follow_up_at=TUESDAY - timedelta(days=30))
    automation.tick(TUESDAY)
    automation.tick(TUESDAY + timedelta(minutes=5))
    assert sorted(n.kind for n in me.inbox()) == ["follow_up", "interview"]
    assert "23 Dec 2026, 05:00" in me.inbox(kind="interview")[0].body
    a.interview_at += timedelta(hours=2)  # moved: say so again
    a.save()
    automation.tick(TUESDAY + timedelta(minutes=10))
    assert len(me.inbox(kind="interview")) == 2


# ------------------------------------------------------ briefing and report
def test_briefing_is_built_from_own_rows():
    me, other = Me(), Me("o@x.io")
    now = timezone.now()
    best = me.match(1, 90)
    me.match(2, 40)
    me.match(3, 95, status="hidden")
    me.match(4, 85, first_seen=now - timedelta(days=3))
    other.match(5, 99)
    due = me.app(6, stage="applied", follow_up_at=now - timedelta(days=1))
    talk = me.app(7, stage="interview_scheduled", interview_at=now + timedelta(days=2))
    me.app(8, stage="archived", follow_up_at=now)
    CompanyFollow.objects.create(user=me.user, name="Acme", checked_at=now, history=[{"date": "2026-12-26", "count": 5, "new": 2}])
    b = me.get("/me/briefing").json()
    assert b["new_jobs"] == 2 and [m["score"] for m in b["best"]] == [90, 85] and b["best"][0]["match_id"] == best.id
    assert [f["application_id"] for f in b["follow_ups"]] == [due.id] and [i["application_id"] for i in b["interviews"]] == [talk.id]
    assert b["companies"] == [{"name": "Acme", "new": 2}] and b["learn"] == ["Docker"]
    empty = Me("e@x.io").get("/me/briefing").json()
    assert empty["new_jobs"] == 0 and empty["best"] == empty["follow_ups"] == empty["learn"] == []


def test_weekly_report_counts_stage_history():
    me, other = Me(), Me("o@x.io")
    now = timezone.now()

    def move(app, stage, days=1):
        ApplicationStageHistory.objects.create(application=app, to_stage=stage, created_at=now - timedelta(days=days))
    me.match(1, 90)
    me.match(2, 30)
    me.match(3, 90, first_seen=now - timedelta(days=20))
    a, b, c = me.app(4, stage="rejected", submitted_at=now - timedelta(days=2)), me.app(5, stage="applied", submitted_at=now), me.app(6, stage="offer", submitted_at=now - timedelta(days=30))
    move(a, "saved"), move(a, "applied"), move(a, "interview_scheduled"), move(a, "interview_completed"), move(a, "rejected")
    move(b, "applied"), move(b, "applied"), move(c, "applied", 30), move(c, "offer")
    x = other.app(7, stage="offer")
    move(x, "offer")
    r = me.get("/me/reports/weekly").json()
    want = {"discovered": 2, "relevant": 1, "saved": 1, "applied": 2, "interviews": 1, "rejections": 1, "offers": 1, "pending": 1}
    assert {k: r[k] for k in want} == want
    assert r["best_categories"] == [{"name": "Robotics and hardware", "count": 1}] and r["missing_skills"] == ["Docker"]
    assert any("follow-up date for 1 application " in s for s in r["next_steps"])
    fresh = Me("e@x.io").get("/me/reports/weekly").json()
    assert fresh["discovered"] == 0 and fresh["next_steps"][0].startswith("Run a search")


def test_undone_application_is_not_counted_as_applied():
    me = Me()
    a = me.app(1, stage="saved")
    ApplicationStageHistory.objects.create(application=a, to_stage="applied")
    assert me.get("/me/reports/weekly").json()["applied"] == 0


# ------------------------------------------------------------- run now
def test_run_now(web, monkeypatch):
    monkeypatch.setenv("EMAIL_HOST", "smtp.example.com")
    monkeypatch.setattr(notify, "send_email", lambda *a: pytest.fail("manual runs only write to the inbox"))
    me = Me()
    me.put("/me/automation", {"email": True, "min_score": 50})
    r = me.post("/me/automation/run", {"task": "daily_search"})
    assert r.status_code == 200 and r.json()["result"].startswith("2 new jobs, 1 with")
    assert me.post("/me/automation/run", {"task": "briefing"}).json() == {"result": "Added to your inbox"}
    assert me.post("/me/automation/run", {"task": "weekly_report"}).status_code == 200
    assert {n.kind for n in me.inbox()} == {"new_jobs", "briefing", "weekly_report"}
    assert {x["task"] for x in me.get("/me/automation").json()["last_runs"]} == {"daily_search", "briefing", "weekly_report"}
    assert me.post("/me/automation/run", {"task": "submit"}).status_code == 422
    assert Me("e@x.io", profile=None).post("/me/automation/run", {"task": "daily_search"}).status_code == 400


def test_run_now_is_limited_and_reports_failure(web, monkeypatch):
    fixed = timezone.now()
    monkeypatch.setattr(automation_views.timezone, "now", lambda: fixed)
    me = Me()
    web.ok, web.jobs = False, []
    assert me.post("/me/automation/run", {"task": "daily_search"}).json() == {"result": "Failed: No job source answered"}
    assert me.post("/me/automation/run", {"task": "daily_search"}).status_code == 429
    assert len(web.calls) == 1


# --------------------------------------------------------- notifications
class FakeSMTP:
    sent, options, fail = [], {}, False

    def __init__(self, **kw):
        FakeSMTP.options = kw

    def send_messages(self, messages):
        if FakeSMTP.fail:
            raise OSError("password=hunter2")
        FakeSMTP.sent += messages
        return len(messages)


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(notify, "get_connection", lambda backend, **kw: FakeSMTP(**kw))
    return FakeSMTP


def test_email_needs_server_setup_and_opt_in(smtp, monkeypatch):
    me = Me()
    send = lambda email=True: notify.deliver(me.user.id, "Hi", "Text", email=email, telegram_chat_id="")
    assert send() == []
    monkeypatch.setenv("EMAIL_HOST", "smtp.example.com")
    monkeypatch.setenv("DEFAULT_FROM", "jobs@example.com")
    assert send(False) == [] and smtp.sent == []
    assert send() == ["email"] and smtp.sent[0].to == ["asha@x.io"] and smtp.sent[0].from_email == "jobs@example.com"
    assert smtp.options["port"] == 587 and smtp.options["use_tls"] and not smtp.options["use_ssl"]
    monkeypatch.setenv("EMAIL_PORT", "465")
    send()
    assert smtp.options["use_ssl"] and not smtp.options["use_tls"]
    assert me.get("/me/automation").json()["email_available"] is True


def test_planned_briefing_is_emailed_and_mail_failure_is_harmless(smtp, monkeypatch, caplog):
    monkeypatch.setenv("EMAIL_HOST", "smtp.example.com")
    monkeypatch.setattr(logging.getLogger("jobagent"), "propagate", True)
    me = Me().on(email=True, daily_search=False, watch_companies=False, weekly_report=False)
    me.match(1, 90)
    automation.tick(TUESDAY)
    assert me.runs()[0].result == "Added to your inbox and sent by email" and "Robotics Engineer at Co1" in smtp.sent[0].body
    smtp.fail = True
    automation.tick(TUESDAY + timedelta(days=1))
    assert me.runs()[1].result == "Added to your inbox" and len(me.inbox()) == 2
    assert "OSError" in caplog.text and "hunter2" not in caplog.text and "Robotics" not in caplog.text


def test_job_titles_cannot_add_mail_headers(smtp, monkeypatch):
    monkeypatch.setenv("EMAIL_HOST", "smtp.example.com")
    assert notify.send_email("a@x.io", "Interview\r\nBcc: all@x.io", "b")
    assert "\n" not in smtp.sent[0].subject and "\nBcc:" not in smtp.sent[0].message().as_string().split("\n\n")[0]


def test_telegram_token_and_text_are_never_logged(monkeypatch, caplog):
    asked = []

    def serve(request):
        asked.append(request)
        if len(asked) == 3:
            raise httpx.ConnectError(f"cannot reach {request.url}")
        return httpx.Response(200 if len(asked) == 1 else 403, json={"ok": True})
    monkeypatch.setattr(httpx, "post", lambda url, **kw: httpx.Client(transport=httpx.MockTransport(serve)).post(url, **kw))
    assert notify.send_telegram("42", "Hi", "text") is False and asked == []  # no token on this server
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:SECRETTOKEN")
    monkeypatch.setattr(logging.getLogger("jobagent"), "propagate", True)
    caplog.set_level(logging.INFO)
    for bad in ("", "@channel", "42/../x", "４２", "1 2"):
        assert notify.send_telegram(bad, "Hi", "t") is False
    assert asked == []
    assert [notify.send_telegram("-1001234", "Hi", "PRIVATE BODY") for _ in range(3)] == [True, False, False]
    assert "SECRETTOKEN" not in caplog.text and "PRIVATE BODY" not in caplog.text and "403" in caplog.text


# ----------------------------------------------------------------- inbox
def test_inbox_is_private_and_can_be_read():
    me, other = Me(), Me("o@x.io")
    for i in range(55):
        notify.add(me.user.id, "new_jobs", f"N{i}", "b", "jobs")
    theirs = notify.add(other.user.id, "x", "secret")
    box = me.get("/me/inbox").json()
    assert box["unread"] == 55 and len(box["items"]) == 50 and box["items"][0]["title"] == "N54"
    assert set(box["items"][0]) == {"id", "kind", "title", "body", "page", "read", "created_at"}
    me.post("/me/inbox/read", {"ids": [box["items"][0]["id"], theirs.id]})
    theirs.refresh_from_db()
    assert not theirs.read and me.get("/me/inbox").json()["unread"] == 54
    me.post("/me/inbox/read", {"ids": []})
    assert me.get("/me/inbox").json()["unread"] == 54
    r = me.c.post("/me/inbox/read", headers=me.h, **JS)  # nothing sent at all
    assert r.status_code == 200 and me.get("/me/inbox").json()["unread"] == 0
    assert other.get("/me/inbox").json()["unread"] == 1
    assert me.post("/me/inbox/read", {"ids": ["x"]}).status_code == 422


def test_scheduler_never_reaches_the_apply_code():
    import inspect
    source = inspect.getsource(automation) + inspect.getsource(automation_views)
    assert not any(word in source for word in ("workflow", "queue_application", ".submit(", "adapters"))
