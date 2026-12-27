"""Interview coach: question bank, selection, scoring, sessions. The model is faked; no network."""
import json
import random
import re
import threading
from fractions import Fraction as F
from math import comb, factorial, gcd, lcm

import pytest
from django.db import connection, transaction
from django.test import Client
from django.urls import path

from jobagent.api import interview_views
from jobagent.api import views as v
from jobagent.assist import ai
from jobagent.jobs.taxonomy import ALIASES
from jobagent.models import Application, InterviewSession, Job, JobMatch, User
from jobagent.prep import interview
from jobagent.prep import interview_bank as bank

urlpatterns = [path("auth/register", v.route(public=True, POST=v.register)), *interview_views.urlpatterns]
pytestmark = pytest.mark.urls(__name__)

JS = {"content_type": "application/json"}
PROFILE = {"full_name": "Asha Rao", "email": "asha@x.io", "phone": "+91 98765 43210", "years_experience": 2, "job_titles": ["Python Developer"],
           "skills": ["Python", "Django", "Git"], "education_summary": "B.Tech in Computer Science",
           "experience": "Python Developer, Acme\nJan 2023 - Present\n• Built REST APIs in Django that serve 20 internal teams",
           "projects": "Line follower robot\n• Programmed a robot that follows a line using a PID loop\nWeather site\n• Made a page that shows the forecast"}
DESC = "Must have Python and Docker. Docker and Kubernetes are key. PostgreSQL is a plus."
STORY = ("At my last company our nightly report was failing before a client deadline. I was responsible for fixing it. I profiled the job, found one slow query "
         "and rewrote it, then I added a test. As a result the report ran in 10 minutes instead of 2 hours, and I learned to measure before changing code.")


class Me:
    def __init__(self, email="asha@x.io", profile=PROFILE):
        self.c = Client()
        self.h = {"Authorization": "Bearer " + self.c.post("/auth/register", {"email": email, "password": "longenough1"}, **JS).json()["token"]}
        self.user = User.objects.get(email=email)
        User.objects.filter(pk=self.user.id).update(profile=profile)

    def get(self, url): return self.c.get(url, headers=self.h)
    def post(self, url, d=None): return self.c.post(url, d or {}, headers=self.h, **JS)
    def delete(self, url): return self.c.delete(url, headers=self.h)

    def match(self, n=1, title="Backend Engineer", desc=DESC):
        job = Job.objects.create(canonical_key=f"{self.user.id}-{n}", company=f"Co{n}", title=title, url=f"https://e.com/{n}", platform="x",
                                 raw={"description": desc})
        return JobMatch.objects.create(user=self.user, job=job, score=70, matched=["Python"], missing=["Docker", "Kubernetes"])

    def start(self, **d):
        r = self.post("/me/interviews", {"kind": "technical", **d})
        assert r.status_code == 200, r.content
        return r.json()

    def answer(self, s, index, text): return self.post(f"/me/interviews/{s['id']}/answer", {"index": index, "answer": text})


def stored(s): return InterviewSession.objects.get(pk=s["id"]).questions
def tech(text): return next(q for q in bank.TECHNICAL if text in q["text"])


# ------------------------------------------------------------------- bank
def test_bank_size_and_shape():
    assert len(bank.TECHNICAL) >= 60 and len(bank.HR) >= 15 and len(bank.APTITUDE) >= 20 and len(bank.CODING) >= 8
    everything = bank.TECHNICAL + bank.HR + bank.PROJECT + bank.PROJECT_GENERAL + bank.APTITUDE + bank.CODING + bank.GENERAL
    assert len({q["id"] for q in everything}) == len(everything) == len({q["text"] for q in everything})
    for q in everything:
        assert q["text"] and q["model"], q
        if q["type"] == "aptitude":
            assert len(set(q["options"])) == 4 and q["correct"] in q["options"]
        elif not q.get("star"):
            assert len(q["points"]) >= 3 and all(p["label"] and p["any"] for p in q["points"]), q["text"]
    known = set(ALIASES.values()) | set(bank.EXTRA_SKILLS)
    assert set(bank.AREA_OF) | set(bank.COVERED_BY) <= known
    assert set(bank.COVERED_BY.values()) <= set(bank.AREA_OF) == {q["skill"] for q in bank.TECHNICAL}


# Every aptitude answer worked out again, apart from the bank's own explanation.
SUMS = {
    "shirt priced": 800 * 0.85, "rises by 20%": (1 - 1.2 * 0.8) * 100, "ratio 4:5": 720 * 5 / 9, "average of 5 numbers": 5 * 18 - 4 * 16,
    "12 days and B in 18": 1 / (F(1, 12) + F(1, 18)), "fills a tank": 1 / (F(1, 6) - F(1, 9)), "pass a pole": 150 / (54 / 3.6),
    "crosses a platform": (120 + 180) / 15 * 3.6, "return by the same road": 2 / (F(1, 40) + F(1, 60)), "bought for Rs 500": (575 - 500) / 500 * 100,
    "10% loss": 1080 / 0.9, "simple interest": 5000 * 0.08 * 3, "compound interest": 10000 * 1.1 ** 2 - 10000,
    "Two fair dice": F(sum(a + b == 8 for a in range(1, 7) for b in range(1, 7)), 36), "3 red and 5 blue": F(comb(3, 2), comb(8, 2)),
    "2, 6, 12": 6 * 7, "3, 5, 9": 2 ** 6 + 1, "LEVEL": factorial(5) / 4, "choose 3 people": comb(7, 3),
    "4 times as old": next(4 * s for s in range(1, 60) if 4 * s + 20 == 2 * (s + 20)), "common factor": gcd(48, 180),
    "still water": 45 / (12 + 3), "40 litres": next(w for w in range(50) if F(30, 10 + w) == F(3, 2)), "clock at 3:30": abs(3.5 * 30 - 30 * 6),
    "Sales were 120": (180 - 120) / 120 * 100, "3 km north": (3 ** 2 + 4 ** 2) ** 0.5,
}
WORDS = {"Three bells": f"9:{lcm(6, 8, 12)}", "100 days": ["Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "Monday", "Tuesday"][100 % 7],
         "CAT is written": "".join(chr(ord(c) + 1) for c in "DOG")}


@pytest.mark.parametrize("q", bank.APTITUDE, ids=lambda q: q["text"][:30])
def test_aptitude_answers_are_right(q):
    text = [val for key, val in WORDS.items() if key in q["text"]]
    if text:
        assert q["correct"] == text[0]
        return
    (expected,) = [val for key, val in SUMS.items() if key in q["text"]]
    number = F(re.search(r"\d[\d,]*(?:[./]\d+)?", q["correct"]).group(0).replace(",", ""))
    assert abs(float(number) - float(expected)) < 0.05, q["text"]


# ---------------------------------------------------------------- scoring
@pytest.mark.parametrize("q", bank.TECHNICAL + bank.CODING, ids=lambda q: q["text"][:40])
def test_model_answers_score_high_and_shortcuts_low(q):
    assert interview.evaluate(q, q["model"])["score"] >= 90
    assert interview.evaluate(q, q["text"])["score"] <= 10                              # the question again
    assert interview.evaluate(q, f"{q['text']} {q['hint']}")["score"] <= 10
    keywords = ", ".join(p["any"][0] for p in q["points"])
    assert interview.evaluate(q, keywords)["score"] <= 50                               # words without explanation


@pytest.mark.parametrize("bad", ["", "   ", "asdf qwer zxcv hjkl", "blah blah blah blah blah blah blah", "?!...", "xkcd bvnm trtr pqrs lkjh"])
def test_empty_and_gibberish_score_zero(bad):
    for q in (bank.TECHNICAL[0], bank.HR[0], bank.HR[-1], bank.CODING[0]):
        f = interview.evaluate(q, bad)
        assert f["score"] == 0 and f["tips"] and f["better_answer"] and f["missing"]


def test_technical_scores_follow_coverage():
    q = tech("list and a tuple")
    good = interview.evaluate(q, "A list is mutable so I can append to it, while a tuple is immutable. That makes a tuple of simple values hashable, so it can "
                                 "be a dictionary key. I use a list when the data grows and a tuple for fixed records.")
    half = interview.evaluate(q, "The main thing is that a list is mutable, so you are able to append items to it whenever you want to.")
    off = interview.evaluate(q, "I enjoy working with my team and we always finish our work on time because we plan it well every week.")
    assert good["score"] >= 90 and good["missing"] == []
    assert 15 <= half["score"] <= 45 and "a tuple cannot be changed" in half["missing"]
    assert off["score"] == 0 and off["communication"] >= 80  # fluent, but not an answer
    assert interview.evaluate(q, good["better_answer"]) == interview.evaluate(q, good["better_answer"])


def test_star_scoring():
    q = next(q for q in bank.HR if "tight deadline" in q["text"])
    good = interview.evaluate(q, STORY)
    assert good["score"] >= 85 and good["accuracy"] is None and len(good["covered"]) == 4
    vague = interview.evaluate(q, "I always meet my deadlines because I am a hard worker and I like to plan things well.")
    assert vague["score"] < 40 and any("Result" in m for m in vague["missing"])
    stuffed = interview.evaluate(q, "situation task action result deadline responsible team project result improved 50% delivered on time")
    assert stuffed["score"] < 30
    we = interview.evaluate(q, "At my college we had a deadline. We planned it, we tested it and we finished on time. We were happy and we learned a lot.")
    assert any("you did yourself" in t for t in we["tips"]) and any("Action" in m for m in we["missing"])


def test_confidence_uses_only_explicit_wording():
    q = tech("list and a tuple")
    sure = interview.evaluate(q, "A list is mutable and a tuple is immutable, so I use a tuple for fixed records.")["confidence"]
    unsure = interview.evaluate(q, "I think a list is mutable, maybe a tuple is immutable, but I'm not sure.")["confidence"]
    assert sure["score"] == 100 and unsure["score"] <= 55
    assert any('"i think"' in n for n in unsure["notes"]) and any("not at your voice" in n for n in unsure["notes"])


def test_communication_flags_long_sentences_and_fillers():
    q = bank.HR[0]
    f = interview.evaluate(q, "um I am a developer and basically " + "I worked on a project and then " * 9 + "um it was good")
    assert f["communication"] < 60
    assert any("shorter sentences" in t for t in f["tips"]) and any("filler" in t for t in f["tips"])


def test_code_answers():
    q = bank.CODING[0]
    code = "def two_sum(nums, target):\n    seen = {}\n    for i, n in enumerate(nums):\n        if target - n in seen:\n" \
           "            return [seen[target - n], i]\n        seen[n] = i\n    return None  # O(n)"
    f = interview.evaluate(q, code)
    assert f["score"] == 100 and f["communication"] is None and any("not run" in t for t in f["tips"])
    assert interview.evaluate(q, "def f(x):\n    return x[0] == {1: 2}")["score"] < 50


def test_aptitude_scoring_accepts_option_letter_or_number():
    q = next(q for q in bank.APTITUDE if "shirt" in q["text"])  # Rs 640|Rs 680|Rs 720|Rs 785
    for ok in ("Rs 680", "rs 680", "680", "B", "(b)"):
        assert interview.evaluate(q, ok)["correct"] is True, ok
    for bad in ("Rs 640", "A", "", "6", "I think it is 680 or 640", "z"):
        f = interview.evaluate(q, bad)
        assert f["correct"] is False and f["score"] == 0, bad
    assert "Rs 680" in interview.evaluate(q, "A")["better_answer"]
    frac = next(q for q in bank.APTITUDE if q["correct"] == "5/36")
    assert interview.evaluate(frac, "5/36")["correct"] and not interview.evaluate(frac, "536")["correct"]


# --------------------------------------------------------------- choosing
JOB = {"title": "Backend Engineer", "company": "Co", "description": DESC, "missing": ["Docker", "Kubernetes"], "matched": ["Python"]}


def test_selection_covers_job_gaps_and_never_repeats():
    for seed in range(20):
        rng = random.Random(seed)
        qs = interview.choose("technical", 4, PROFILE, JOB, set(), rng)
        assert {"Docker", "Python"} <= {q["skill"] for q in qs}, [q["skill"] for q in qs]
        for kind in interview.KINDS:
            qs = interview.choose(kind, 15, PROFILE, JOB, set(), rng)
            assert len(qs) == 15 == len({q["id"] for q in qs}) == len({q["text"] for q in qs}), kind
            assert not any("{" in q["text"] and "[]" not in q["text"] for q in qs)


def test_unknown_field_gets_open_questions_and_no_coding():
    nurse = {"skills": ["Patient Care", "Nursing"], "job_titles": ["Nurse"]}
    qs = interview.choose("mixed", 15, nurse, None, set(), random.Random(1))
    assert "coding" not in {q["type"] for q in qs} and {"Patient Care", "Nursing"} <= {q["skill"] for q in qs}
    assert not {q["skill"] for q in qs if q["type"] == "technical"} & {"Java", "React", "SEO"}
    assert len(interview.choose("mixed", 6, {}, None, set())) == 6


def test_project_questions_use_the_profile():
    qs = interview.choose("project", 6, PROFILE, None, set(), random.Random(2))
    text = " ".join(q["text"] for q in qs)
    assert '"Line follower robot"' in text and '"Python Developer, Acme"' in text and "2023" not in text and "98765" not in text
    assert len(interview.choose("project", 5, {}, None, set())) == 5


# ---------------------------------------------------------------- sessions
@pytest.mark.django_db
def test_session_flow_order_and_no_leaks():
    me = Me()
    m = me.match()
    s = me.start(match_id=m.id, count=3)
    assert s["job"] == {"title": "Backend Engineer", "company": "Co1"} and (s["total"], s["answered"], s["finished"]) == (3, 0, False)
    full = stored(s)

    def leaks(payload, upto):
        blob = json.dumps(payload)
        return [q["text"] for q in full[upto:] if q["model"][:60] in blob or any(json.dumps(p["label"])[1:-1] in blob for p in q["points"])]
    assert set(s["question"]) <= {"index", "type", "text", "hint", "options"} and not leaks(s, 0)
    assert me.get(f"/me/interviews/{s['id']}").json() == s
    assert not leaks(me.get("/me/interviews").json(), 0)

    assert me.answer(s, 1, "too early").status_code == 409
    r = me.answer(s, 0, full[0]["model"])
    assert r.status_code == 200 and r.json()["feedback"]["ai_feedback"] is None and r.json()["next"]["index"] == 1
    assert not leaks(r.json(), 1)
    assert me.answer(s, 0, "again").status_code == 409
    assert not leaks(me.get(f"/me/interviews/{s['id']}/report").json(), 1)
    me.answer(s, 1, "")
    last = me.answer(s, 2, full[2]["model"]).json()
    assert last["finished"] is True and last["next"] is None
    assert me.answer(s, 2, "more").status_code == 409 and me.answer(s, 3, "more").status_code == 409

    rep = me.get(f"/me/interviews/{s['id']}/report").json()
    assert rep["answered"] == rep["total"] == 3 and rep["items"][1]["feedback"]["score"] == 0 and rep["strengths"] and rep["improve"]
    assert "does not predict" in rep["note"] and rep["by_type"]["technical"] == rep["score"]
    row = me.get("/me/interviews").json()[0]
    assert row["finished"] and row["score"] == rep["score"] and row["created_at"]
    p = me.get("/me/interviews/progress").json()
    assert p["sessions"] == 1 and p["trend"][0]["score"] == rep["score"] and p["by_type"] == rep["by_type"] and full[1]["skill"] in p["weakest"]


@pytest.mark.django_db
def test_aptitude_does_not_reveal_answer_until_answered():
    me = Me()
    s = me.start(kind="aptitude", count=3)
    q = stored(s)[0]
    assert len(s["question"]["options"]) == 4 and q["model"] not in json.dumps(s) and "correct" not in json.dumps(s)
    f = me.answer(s, 0, q["correct"]).json()["feedback"]
    assert f["correct"] is True and f["score"] == 100 and q["model"] in f["better_answer"]


@pytest.mark.django_db
def test_finish_early_delete_and_recent_questions():
    me = Me()
    s = me.start(kind="hr", count=3)
    me.answer(s, 0, STORY)
    rep = me.post(f"/me/interviews/{s['id']}/finish").json()
    assert rep["answered"] == 1 and len(rep["items"]) == 1 and "2 questions were not answered" in rep["note"]
    assert me.post(f"/me/interviews/{s['id']}/finish").status_code == 200  # safe to repeat
    assert me.answer(s, 1, STORY).status_code == 409
    assert me.get(f"/me/interviews/{s['id']}").json()["question"] is None
    second = me.start(kind="hr", count=15)
    asked = {q["id"] for q in stored(s)}
    assert not asked & {q["id"] for q in stored(second)}
    empty = me.start(kind="hr")
    assert me.post(f"/me/interviews/{empty['id']}/finish").json()["score"] is None
    assert [x["id"] for x in me.get("/me/interviews").json()] == [empty["id"], second["id"], s["id"]]
    assert me.delete(f"/me/interviews/{s['id']}").status_code == 200 and me.get(f"/me/interviews/{s['id']}").status_code == 404


@pytest.mark.django_db
def test_other_users_get_404():
    a, b = Me(), Me("b@x.io")
    m = a.match()
    app = Application.objects.create(user=a.user, job=m.job)
    s = a.start(application_id=app.id)
    assert s["job"]["company"] == "Co1"
    url = f"/me/interviews/{s['id']}"
    assert b.get(url).status_code == b.get(url + "/report").status_code == b.post(url + "/finish").status_code == b.delete(url).status_code == 404
    assert b.answer(s, 0, "hello").status_code == 404
    for d in ({"match_id": m.id}, {"application_id": app.id}):
        assert b.post("/me/interviews", {"kind": "hr", **d}).status_code == 404
    assert b.get(f"/me/interviews/prep?match_id={m.id}").status_code == 404
    assert b.get("/me/interviews").json() == [] and b.get("/me/interviews/progress").json()["sessions"] == 0
    assert InterviewSession.objects.get(pk=s["id"]).answers == [] and a.c.get(url).status_code == 401


@pytest.mark.django_db
def test_bad_input():
    me = Me()
    m = me.match()
    for d in ({"kind": "poker"}, {"kind": "hr", "count": 2}, {"kind": "hr", "count": 16}, {"kind": "hr", "match_id": 0}, {}):
        assert me.post("/me/interviews", d).status_code == 422, d
    assert me.post("/me/interviews", {"kind": "hr", "match_id": m.id, "application_id": 1}).status_code == 400
    assert me.get("/me/interviews/prep?match_id=abc").status_code == 400
    s = me.start()
    assert me.answer(s, 0, "x" * 8001).status_code == 422 and me.answer(s, -1, "x").status_code == 422
    assert me.answer(s, 0, "a\u0000b").status_code == 400


@pytest.mark.django_db
def test_prep():
    me = Me()
    m = me.match()
    p = me.get(f"/me/interviews/prep?match_id={m.id}").json()
    assert p["job"]["company"] == "Co1" and any("Docker" in q["why"] and "isn't on your profile" in q["why"] for q in p["likely_questions"])
    assert any("REST APIs in Django" in x for x in p["star_prompts"]) and p["questions_to_ask"]
    assert any(x.startswith("Docker: the job mentions it") for x in p["study"]) and any(x.startswith("Python: the job wants it") for x in p["study"])
    assert me.get(f"/me/interviews/prep?match_id={m.id}").json() == p
    bare = Me("n@x.io", {}).get("/me/interviews/prep").json()
    assert bare["job"] is None and bare["likely_questions"] and bare["star_prompts"] and bare["study"]


@pytest.mark.django_db(transaction=True)
def test_two_answers_at_once_save_only_one():
    me = Me()
    s = me.start(kind="hr", count=3)
    gate, results = threading.Barrier(4), []

    def send():
        try:
            gate.wait()
            interview.answer(me.user.id, s["id"], 0, STORY)
            results.append("saved")
        except interview.InterviewError as e:
            results.append(e.status)
        finally:
            connection.close()
    threads = [threading.Thread(target=send) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(map(str, results)) == ["409", "409", "409", "saved"]
    assert len(InterviewSession.objects.get(pk=s["id"]).answers) == 1


# --------------------------------------------------------------------- AI
def fake_ai(monkeypatch, reply):
    seen = {}

    def chat_json(p, system, user, schema, max_tokens=700):
        seen.update(user=user, thread=threading.current_thread())
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(ai, "resolve", lambda choice="auto": ai.Provider("ollama", "fake", True))
    monkeypatch.setattr(ai, "chat_json", chat_json)
    return seen


def ask(me, kind="hr"):
    s = me.start(kind=kind, count=3)
    if kind == "hr":  # a fixed question that STORY answers
        InterviewSession.objects.filter(pk=s["id"]).update(questions=[q for q in bank.HR if q.get("star")][:3])
    return s, me.answer(s, 0, STORY if kind == "hr" else stored(s)[0]["model"]).json()["feedback"]


@pytest.mark.django_db
def test_ai_adds_comments_but_not_the_score(monkeypatch):
    better = "At my last company our nightly report was failing before a client deadline. I profiled the job, rewrote one slow query and added a test."
    seen = fake_ai(monkeypatch, {"feedback": "Clear story.", "better_answer": better})
    me = Me()
    s, f = ask(me)
    assert f["ai_feedback"] == "Clear story." and f["better_answer"] == better
    assert f["score"] == interview.evaluate(stored(s)[0], STORY)["score"]
    assert seen["thread"] is not threading.main_thread()
    assert "asha@x.io" not in seen["user"] and "98765" not in seen["user"]
    assert me.get(f"/me/interviews/{s['id']}/report").json()["items"][0]["feedback"] == f  # saved too


@pytest.mark.django_db(transaction=True)
def test_answer_is_saved_and_unlocked_while_the_model_thinks(monkeypatch):
    me, during = Me(), {}

    def chat_json(*a, **kw):  # another connection sees the committed answer and can lock the row at once
        try:
            with transaction.atomic():
                during["answers"] = len(InterviewSession.objects.select_for_update(nowait=True).get().answers)
        finally:
            connection.close()
        return {"feedback": "ok", "better_answer": ""}
    fake_ai(monkeypatch, {})
    monkeypatch.setattr(ai, "chat_json", chat_json)
    _, f = ask(me)
    assert during == {"answers": 1} and f["ai_feedback"] == "ok"


@pytest.mark.django_db
@pytest.mark.parametrize("invented", ["At Google I rewrote one slow query and the nightly report ran in 10 minutes.",
                                      "I rewrote one slow query and saved the client 45% of the cost of the report.",
                                      "I rewrote one slow query with Kubernetes and the nightly report ran in 10 minutes.",
                                      "I rewrote one slow query and saved the client forty percent of the cost."])
def test_ai_cannot_invent_facts(monkeypatch, invented):
    fake_ai(monkeypatch, {"feedback": "Good.", "better_answer": invented})
    s, f = ask(Me())
    assert f["ai_feedback"] == "Good." and f["better_answer"] == stored(s)[0]["model"]


@pytest.mark.django_db
def test_ai_does_not_replace_checked_answers_and_may_fail(monkeypatch):
    fake_ai(monkeypatch, {"feedback": 7, "better_answer": "A tuple is the same thing as a list in every way."})
    s, f = ask(Me(), "coding")
    assert f["better_answer"] == stored(s)[0]["model"] and f["ai_feedback"] is None
    fake_ai(monkeypatch, ai.AIUnavailable("down"))
    _, f = ask(Me("c@x.io"))
    assert f["score"] > 0 and f["ai_feedback"] is None


@pytest.mark.django_db
def test_ai_is_skipped_for_aptitude_and_empty_answers(monkeypatch):
    seen = fake_ai(monkeypatch, {"feedback": "x", "better_answer": "y"})
    me = Me()
    s = me.start(kind="aptitude", count=3)
    me.answer(s, 0, "A")
    me.answer(me.start(kind="hr", count=3), 0, "")
    assert not seen
