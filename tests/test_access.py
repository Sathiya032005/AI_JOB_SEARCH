"""One user must never reach another user's rows, by any address that takes an id."""
import json
import re

import pytest
from django.urls import get_resolver
from test_core import PROFILE, Me

from jobagent import models as m
from jobagent.applications import tracker

pytestmark = pytest.mark.django_db
SKIP = {"me/input/<str:key>", "me/platforms/<str:platform>", "me/platforms/<str:platform>/connect",
        "me/platforms/<str:platform>/session"}  # keyed by a platform name inside the caller's own data


def _everything(me):
    match = me.match(1)
    job = match.job
    app = m.Application.objects.create(user=me.user, job=job, status=m.AppStatus.MANUAL)
    tracker.set_stage(app, m.Stage.APPLIED, "private note")
    m.UserApplicationAnswer.objects.create(user=me.user, category="notice_period", question="Notice?", source="manual_edit", answer="30 days")
    doc = m.CareerDocument.objects.create(user=me.user, job=job, kind="cover_letter", title="Letter", content="Private letter")
    note = me.post("/me/knowledge", {"title": "Note", "text": "Private note about my plans."}).json()
    session = me.post("/me/interviews", {"kind": "technical", "count": 3}).json()
    company = me.post("/me/companies", {"name": "Acme", "careers_url": "https://boards.greenhouse.io/acme"}).json()
    practice = me.post("/me/practice", {"kind": "aptitude", "count": 5}).json()
    return {"round_id": practice["id"], "module": "hired", "roadmap_id": "no-such-roadmap", "match_id": match.id, "app_id": app.id, "answer_id": m.UserApplicationAnswer.objects.get().id, "doc_id": doc.id,
            "knowledge": note["id"], "session_id": session["id"], "company_id": company["id"]}


def _snapshot(user):
    return {k.__name__: json.dumps(list(k.objects.filter(**{f: user.id}).order_by("id").values()), default=str) for k, f in (
        (m.JobMatch, "user_id"), (m.Application, "user_id"), (m.ApplicationStageHistory, "application__user_id"), (m.CareerDocument, "user_id"),
        (m.UserApplicationAnswer, "user_id"), (m.KnowledgeDocument, "user_id"), (m.InterviewSession, "user_id"), (m.CompanyFollow, "user_id"),
        (m.PracticeRound, "user_id"), (m.RoadmapProgress, "user_id"))}


BODIES = [{}, {"stage": "offer"}, {"status": "saved"}, {"answer": "x", "index": 0}, {"content": "x"}, {"decision": "approve"}, {"name": "x"},
          {"answers": {}}, {"index": 0, "choice": None}, {"ids": ["x"], "confirmed": True}, {"location": "x"}]


def test_no_address_reaches_another_users_rows():
    owner, other = Me(), Me("mallory@x.io", {**PROFILE, "full_name": "Mallory"})
    ids = _everything(owner)
    before, tried = _snapshot(owner.user), 0
    for p in get_resolver().url_patterns:
        route = str(p.pattern)
        if "<" not in route or route in SKIP:
            continue

        def fill(match):
            name = match.group(1)
            return str(ids["knowledge" if route.startswith("me/knowledge") else name])
        url = "/" + re.sub(r"<\w+:(\w+)>", fill, route)
        for method in ("get", "post", "put", "patch", "delete"):
            for body in BODIES if method in ("post", "put", "patch") else [None]:
                r = getattr(other.c, method)(url, *([body] if body is not None else []), headers=other.h,
                                             **({"content_type": "application/json"} if body is not None else {}))
                assert r.status_code in (400, 404, 405, 422), (method, url, body, r.status_code, r.content[:200])
                assert b"rivate" not in r.content
                tried += 1
        assert _snapshot(owner.user) == before, url
    assert tried > 300


def test_ids_inside_a_request_body_are_checked_too():
    owner, other = Me(), Me("mallory@x.io", {**PROFILE, "full_name": "Mallory"})
    ids = _everything(owner)
    mid = ids["match_id"]
    assert other.post("/me/documents", {"kind": "cover_letter", "match_id": mid}).status_code == 404
    assert other.post("/me/interviews", {"kind": "mixed", "match_id": mid, "count": 3}).status_code == 404
    assert other.post("/me/interviews", {"kind": "mixed", "application_id": ids["app_id"], "count": 3}).status_code == 404
    r = other.post("/me/assistant", {"question": "Am I eligible for this job?", "match_ids": [mid]})
    assert b"Co1" not in r.content and b"rivate" not in r.content
    r = other.post("/me/assistant", {"question": "What are my private plans?"})
    assert b"about my plans" not in r.content
    r = other.get(f"/me/jobs/compare?ids={mid},{mid + 1}")
    assert r.status_code in (400, 404) and b"Co1" not in r.content
