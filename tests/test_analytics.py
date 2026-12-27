"""Job filters and /me/stats."""
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from jobagent.jobs import analytics
from jobagent.models import Application, Job, JobMatch, User

JSON = {"content_type": "application/json"}


def mk_user(email="s@x.io"):
    c = Client()
    r = c.post("/auth/register", {"email": email, "password": "longenough1"}, **JSON)
    return c, {"Authorization": f"Bearer {r.json()['token']}"}, User.objects.get(email=email)


def mk_match(user, n, score, *, remote=False, platform="greenhouse", status="new", missing=(), raw=None, title=None):
    job = Job.objects.create(canonical_key=f"k{user.id}-{n}", company=f"Co{n}", title=title or f"Dev {n}",
                             location="Remote" if remote else "Pune", url=f"https://e.com/{n}", platform=platform,
                             raw={"source": "Remotive", "posted": f"2026-01-{n:02d}", "remote": remote, **(raw or {})})
    return JobMatch.objects.create(user=user, job=job, score=score, missing=list(missing), matched=["Python"],
                                   status=status)


@pytest.mark.django_db
def test_job_filters_and_sorting():
    c, h, u = mk_user()
    mk_match(u, 1, 90, remote=True, raw={"salary_max": 90000})
    mk_match(u, 2, 60, platform="lever", status="applied", raw={"salary_max": 150000})
    mk_match(u, 3, 40, title="Data Nurse", status="hidden")
    get = lambda q="": c.get(f"/me/jobs{q}", headers=h)
    assert [j["score"] for j in get().json()] == [90, 60, 40]
    assert [j["score"] for j in get("?min_score=50").json()] == [90, 60]
    assert [j["company"] for j in get("?remote=true").json()] == ["Co1"]
    assert {j["company"] for j in get("?remote=false").json()} == {"Co2", "Co3"}
    assert [j["company"] for j in get("?platform=LEVER").json()] == ["Co2"]
    assert [j["company"] for j in get("?status=hidden").json()] == ["Co3"]
    assert [j["company"] for j in get("?q=nurse").json()] == ["Co3"]
    assert [j["company"] for j in get("?q=python+dev").json()] == ["Co1", "Co2"]
    assert [j["company"] for j in get("?sort=salary").json()][:2] == ["Co2", "Co1"]
    assert [j["company"] for j in get("?sort=newest").json()] == ["Co3", "Co2", "Co1"]
    assert [j["company"] for j in get("?sort=company&limit=2&offset=1").json()] == ["Co2", "Co3"]
    for bad in ("?min_score=abc", "?remote=maybe", "?status=zzz", "?sort=random", "?limit=x"):
        assert get(bad).status_code == 400, bad
    other_c, other_h, _ = mk_user("o@x.io")
    assert other_c.get("/me/jobs", headers=other_h).json() == []


@pytest.mark.django_db
def test_stats_empty_and_requires_login():
    c, h, _ = mk_user()
    assert c.get("/me/stats").status_code == 401
    s = c.get("/me/stats", headers=h).json()
    assert s["applications"]["total"] == 0 and s["response_rate"] is None and s["completion_rate"] is None
    assert s["matches"]["avg_score"] is None and s["top_missing_skills"] == []
    assert len(s["per_week"]) == analytics.WEEKS and all(w["applications"] == 0 for w in s["per_week"])


@pytest.mark.django_db
def test_stats_numbers():
    c, h, u = mk_user()
    for i, sc, ms, st in [
        (1, 80, ["Docker", "AWS"], "new"), (2, 60, ["Docker"], "applied"),
        (3, 10, ["Rust"], "hidden"), (4, 70, [], "new")]:
        mk_match(u, i, sc, missing=ms, status=st)
    now = timezone.now()
    for i, (st, ago) in enumerate([("submitted", 0), ("submitted", 8), ("interview", 9), ("failed", 0),
                                   ("cancelled", 0), ("queued", 0)]):
        job = Job.objects.create(canonical_key=f"a{i}", company="C", title="T", url="https://e.com/a", platform="x")
        Application.objects.create(user=u, job=job, status=st,
                                   submitted_at=now - timedelta(days=ago) if st in ("submitted", "interview") else None)
    s = c.get("/me/stats", headers=h).json()
    assert s["applications"]["by_status"] == {"submitted": 2, "interview": 1, "failed": 1, "cancelled": 1, "queued": 1}
    assert s["applications"]["total"] == 6 and s["applications"]["submitted"] == 2
    assert s["matches"]["avg_score"] == 70.0 and s["matches"]["strong"] == 2  # hidden job ignored
    assert s["top_missing_skills"][0] == {"skill": "Docker", "count": 2}
    assert {t["skill"] for t in s["top_missing_skills"]} == {"Docker", "AWS"}
    assert s["response_rate"] == round(1 / 3, 3)
    assert s["completion_rate"] == round(3 / 4, 3)  # a reply means it was sent; queued and cancelled are not attempts
    assert sum(w["applications"] for w in s["per_week"]) == 3
    assert s["per_week"][-1]["applications"] >= 1
    assert s["funnel"]["found"] == 4 and s["funnel"]["applied_marked"] == 1
    other_c, other_h, _ = mk_user("o@x.io")
    assert other_c.get("/me/stats", headers=other_h).json()["applications"]["total"] == 0


def test_flag_parser():
    assert analytics._flag("YES") is True and analytics._flag("0") is False and analytics._flag("") is None
