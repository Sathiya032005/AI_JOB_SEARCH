"""Openings read from employers' own job boards. The boards are faked; no network."""
from datetime import timedelta

import pytest
from django.utils import timezone
from test_core import Me

from jobagent.jobs import companies, employers, jobsearch
from jobagent.jobs.jobsearch import Posting
from jobagent.models import EmployerBoard, EmployerJob

pytestmark = pytest.mark.django_db


def post(n, title="Robotics Engineer", loc="Bengaluru, India", desc="Build robots with ROS.", **kw):
    return Posting("x", title, "whatever", f"https://boards.greenhouse.io/acme/jobs/{n}", loc, desc, posted="2026-12-01", **kw)


def board(name="Acme", key="greenhouse:acme"):
    return EmployerBoard.objects.create(key=key, name=name)


def test_directory_has_readable_boards():
    names = [d["name"] for d in companies.DIRECTORY]
    assert len(names) == len(set(names)) >= 130 and len(employers.boards()) >= 110


def test_store_cleans_and_replaces():
    b = board()
    n = employers.store(b, [post(1), post(1), post(2, title=" "), Posting("x", "Bad", "c", "javascript:alert(1)"), post(3, desc="a\x00b" + "x" * 9000)])
    assert n == 2 and b.jobs.get(url__endswith="/3").description.startswith("ab") and len(b.jobs.get(url__endswith="/3").description) <= employers.TEXT
    assert set(b.jobs.values_list("company", flat=True)) == {"Acme"}
    employers.store(b, [post(4)])
    assert [j.url[-1] for j in b.jobs.all()] == ["4"]


def test_find_by_words_titles_and_place():
    b = board()
    employers.store(b, [post(1), post(2, title="Accountant", desc="Work next to our robotics team."), post(3, title="Robotics Lead", loc="Berlin"), post(4, title="Chef", desc="Cook."),
                        post(5, title="Data Engineer", desc="Pipelines")])
    urls = lambda found: [p.url[-1] for p in found]
    assert urls(employers.find(["robotics"], [], "Bengaluru"))[0] == "1" and set(urls(employers.find(["robotics"], [], "Bengaluru"))) == {"1", "2", "3"}
    assert set(urls(employers.find(["robot"], [], None))) == {"1", "2", "3"}
    assert set(urls(employers.find([], ["Robotics Engineer"], None))) == {"1", "3"}  # "engineer" alone is not a match
    assert employers.find(["c++"], [], None) == [] and employers.find(["'; drop"], [], None) == [] and employers.find([], [], None) == []
    assert employers.find(["robotics"], [], None)[0].source == "Acme careers"


def test_refresh_reads_due_boards_once(monkeypatch):
    calls = []

    async def fake(kind, slug):
        calls.append(slug)
        if slug == "bad":
            raise RuntimeError("down")
        return [post(1)]
    monkeypatch.setattr(employers, "boards", lambda: {"greenhouse:acme": ("Acme", "greenhouse", "acme"), "lever:bad": ("Bad", "lever", "bad")})
    monkeypatch.setattr(employers, "_read", fake)
    board("Old", "greenhouse:gone")
    assert employers.refresh() == 1 and sorted(calls) == ["acme", "bad"]
    assert not EmployerBoard.objects.filter(key="greenhouse:gone").exists()
    assert EmployerBoard.objects.get(key="lever:bad").error == "RuntimeError"
    assert employers.refresh() == 0 and len(calls) == 2  # nothing is due
    EmployerBoard.objects.update(refreshed_at=timezone.now() - timedelta(days=2), tried_at=timezone.now() - timedelta(days=2))
    employers.refresh()
    assert len(calls) == 4
    assert employers.status()["jobs"] == 1


def test_an_empty_answer_keeps_the_old_jobs_until_it_repeats(monkeypatch):
    async def nothing(kind, slug): return []
    monkeypatch.setattr(employers, "boards", lambda: {"greenhouse:acme": ("Acme", "greenhouse", "acme")})
    monkeypatch.setattr(employers, "_read", nothing)
    b = board()
    employers.store(b, [post(1)])
    old = timezone.now() - timedelta(days=2)
    for left in (1, 0):
        EmployerBoard.objects.update(refreshed_at=old, tried_at=old)
        employers.refresh()
        assert EmployerJob.objects.count() == left


def test_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("JOBAGENT_EMPLOYER_JOBS", "0")
    assert employers.refresh() == 0 and employers.status()["enabled"] is False and not EmployerBoard.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_search_uses_the_stored_jobs(monkeypatch):
    me = Me()
    employers.store(board(), [post(1)])
    monkeypatch.setattr(jobsearch, "SOURCES", {}, raising=False)

    async def offline(*a, **k): raise jobsearch.httpx.ConnectError("offline")
    monkeypatch.setattr(jobsearch, "_get_json", offline, raising=False)
    monkeypatch.setattr(jobsearch.httpx.AsyncClient, "get", offline)
    monkeypatch.setattr(jobsearch.httpx.AsyncClient, "post", offline)
    r = me.post("/me/jobs/search", {"query": "robotics"})
    assert r.status_code == 200, r.content[:300]
    s = next(s for s in r.json()["sources"] if s["name"] == "Employer career pages")
    assert s["ok"] and s["count"] == 1
    assert "Acme" in [j["company"] for j in me.get("/me/jobs").json()["items" if isinstance(me.get("/me/jobs").json(), dict) else slice(None)]]
    assert me.get("/me/employer-jobs").json()["jobs"] == 1
