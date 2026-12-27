"""Cover letters and ATS resume tips. The AI path is faked; no network."""
import json

import httpx
import pytest
from django.test import Client

from jobagent.assist import ai
from jobagent.career import coach
from jobagent.models import Job, JobMatch, User

PROFILE = {
    "full_name": "Ravi Kumar", "email": "ravi@x.io", "phone": "+91 98765 43210", "years_experience": 3,
    "job_titles": ["Python Developer"], "skills": ["Python", "Django", "PostgreSQL"],
    "education_summary": "B.Tech in Computer Science, JNTU",
    "experience": "Python Developer, Acme\nJan 2021 - Present\n"
                  "\u2022 Built REST APIs in Django that serve 20 internal teams\n\u2022 Deployed services on AWS with Docker",
}
JD = ("Senior Python Developer. Required: Python, Django, Kubernetes. Python and Kubernetes are key. "
      "We use PostgreSQL and AWS. 5+ years of experience.")


def test_resume_tips_truthful_gap_analysis():
    t = coach.resume_tips(PROFILE, title="Python Developer", description=JD)
    matched = {m["keyword"] for m in t["matched"]}
    missing = {m["keyword"] for m in t["missing"]}
    assert {"Python", "Django", "PostgreSQL"} <= matched and "Kubernetes" in missing
    assert "AWS" in matched and "AWS" in t["add_to_skills"] and "Docker" not in missing  # only in experience text
    assert t["experience"] == {"required_years": 5, "your_years": 3.0, "ok": False}
    assert 0 <= t["score"] <= 100 and t["suggestions"]
    assert any("Kubernetes" in s and "genuinely" in s for s in t["suggestions"])  # never tells them to fake it
    assert all(m["keyword"] not in {x["keyword"] for x in t["matched"]} for m in t["missing"])


def test_resume_tips_scores_order_and_empty_profile():
    good = coach.resume_tips(PROFILE, title="Python Developer", description="Python Django PostgreSQL")
    bad = coach.resume_tips(PROFILE, title="Nurse", description="Patient care, Tableau, Tally, Zendesk")
    assert good["score"] > 80 > 40 > bad["score"] or good["score"] > bad["score"] + 40
    empty = coach.resume_tips({}, title="Python Developer", description=JD)
    assert empty["matched"] == [] and empty["score"] < 40


def test_cover_letter_template_is_grounded():
    r = coach.cover_letter(PROFILE, company="Globex", title="Python Developer", description=JD, use_ai=False)
    text = r["cover_letter"]
    assert r["source"] == "template"
    assert text.startswith("Dear Globex Hiring Team,") and "Ravi Kumar" in text and "ravi@x.io" in text
    assert "3 years of professional experience" in text
    assert "Built REST APIs in Django" in text  # quoted from the user's own resume
    assert "Kubernetes" not in text  # a skill they lack is never claimed
    assert "[Your name]" not in text and r["warnings"] == []
    for tone in coach.TONES:
        assert coach.cover_letter(PROFILE, company="G", title="T", description=JD, tone=tone,
                                  use_ai=False)["tone"] == tone
    anon = coach.cover_letter({"skills": ["Python"]}, company="", title="Dev", description="Python", use_ai=False)
    assert "[Your name]" in anon["cover_letter"] and anon["warnings"]


def _fake_anthropic(monkeypatch, text, seen=None):
    def post(url, **kw):
        if seen is not None:
            seen.append((url, kw))
        return httpx.Response(200, json={"content": [{"type": "text", "text": text}]},
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(ai.httpx, "post", post)


def test_ai_used_only_with_key_and_falls_back(monkeypatch):
    letter = "Dear team, " + "I build Python and Django systems. " * 6 + "Ravi Kumar"
    seen = []
    _fake_anthropic(monkeypatch, letter, seen)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert coach.cover_letter(PROFILE, company="G", title="T", description=JD)["source"] == "template"
    assert seen == []  # no key, no call
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("AI_PROVIDER", "auto")
    monkeypatch.setattr(ai, "ollama_models", lambda refresh=False: None)
    assert coach.cover_letter(PROFILE, company="G", title="T", description=JD)["source"] == "template"
    assert seen == []  # a key alone isn't permission to send a resume to a cloud service
    monkeypatch.setenv("AI_PROVIDER", "anthropic")
    r = coach.cover_letter(PROFILE, company="G", title="T", description=JD)
    assert r["source"] == "ai" and r["cover_letter"] == letter
    assert seen[0][1]["json"]["model"] == "claude-sonnet-5-5" and seen[0][1]["headers"]["x-api-key"] == "sk-test"
    assert "password" not in json.dumps(seen[0][1]["json"]).lower()
    # an invented years claim is rejected, and a broken API falls back
    _fake_anthropic(monkeypatch, letter + " I have 12 years of experience.")
    assert coach.cover_letter(PROFILE, company="G", title="T", description=JD)["source"] == "template"
    monkeypatch.setattr(ai.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("down")))
    assert coach.cover_letter(PROFILE, company="G", title="T", description=JD)["source"] == "template"
    assert coach.cover_letter(PROFILE, company="G", title="T", description=JD, use_ai=False)["source"] == "template"


@pytest.mark.django_db
def test_coach_endpoints(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c, js = Client(), {"content_type": "application/json"}

    def login(email):
        return {"Authorization": f"Bearer {c.post('/auth/register', {'email': email, 'password': 'longenough1'}, **js).json()['token']}"}

    h, other = login("coach@x.io"), login("coach2@x.io")
    job = Job.objects.create(canonical_key="k1", company="Globex", title="Python Developer", url="https://e.com/1",
                             platform="x", raw={"description": JD})
    m = JobMatch.objects.create(user=User.objects.get(email="coach@x.io"), job=job, score=60)
    cl, tips = f"/me/jobs/{m.id}/cover-letter", f"/me/jobs/{m.id}/resume-tips"

    assert c.post(cl, headers=h, **js).status_code == 400  # no profile yet
    assert c.put("/me/profile", PROFILE, headers=h, **js).status_code == 200
    r = c.post(cl, headers=h, **js)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"cover_letter", "source", "tone", "matched_skills", "warnings"} and body["source"] == "template"
    assert "Globex" in body["cover_letter"]
    assert c.post(cl, {"tone": "concise"}, headers=h, **js).json()["tone"] == "concise"
    assert c.post(cl, {"tone": "rude"}, headers=h, **js).status_code == 422

    t = c.get(tips, headers=h).json()
    assert set(t) >= {"score", "verdict", "matched", "missing", "suggestions", "experience", "title"}
    assert "Kubernetes" in {x["keyword"] for x in t["missing"]}

    for url, call in ((cl, c.post), (tips, c.get)):  # another user's job, a missing job, no token
        assert call(url, headers=other, **js).status_code == 404
        assert call(url.replace(str(m.id), "999999"), headers=h, **js).status_code == 404
        assert call(url, **js).status_code == 401
