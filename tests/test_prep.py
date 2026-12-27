"""Roadmaps, timed practice, the plan for one job, resume fixes and interview follow-ups."""
import json
import random
import re
from datetime import date, timedelta
from itertools import permutations
from math import isqrt

import pytest
from django.utils import timezone
from test_core import PROFILE, Me

from jobagent.career import documents
from jobagent.models import CareerDocument, JobMatch, PracticeRound, RoadmapProgress
from jobagent.prep import aptitude, practice, quiz_bank, roadmap_content, roadmaps

db = pytest.mark.django_db


# --------------------------------------------------------------- content
def test_roadmap_content_is_complete():
    assert len(roadmap_content.ROADMAPS) >= 40 and len(roadmap_content.TOPICS) >= 200
    for r in roadmap_content.ROADMAPS.values():
        assert r["stages"][-1] == "hired" and len(set(r["stages"])) == len(r["stages"]) and set(r["stages"]) <= set(roadmap_content.MODULES)
    for m in roadmap_content.MODULES.values():
        assert m["link"].startswith("https://") and m["hours"] > 0 and all(2 <= len(t["points"]) <= 6 for t in m["topics"])
        assert m["quiz"] is None or len(quiz_bank.TECH[m["quiz"]]) >= practice.CHECK_SIZE


def test_quiz_bank_shape_and_no_length_giveaway():
    qs = [q for v in quiz_bank.TECH.values() for q in v]
    assert len(qs) >= 200 and len({q["id"] for q in qs}) == len(qs)
    for q in qs:
        assert len({o.lower() for o in q["options"]}) == 4 and q["correct"] in q["options"] and q["why"].endswith(".")
    longest = sum(len(q["correct"]) == max(map(len, q["options"])) for q in qs)
    assert longest / len(qs) < 0.4, "always choosing the longest option must not pay off"


NUM = lambda t: [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?<!,)", t)]


def _solve(fn, text):
    """The answer worked out from the wording alone, by another route than the generator. None: not covered here."""
    n = NUM(text)
    if fn == "percent":
        if "What is" in text and "% of" in text: return str(n[0] * n[1] // 100)
        if "discount" in text: return f"Rs {n[0] - n[0] * n[1] / 100:,.0f}"
        change = round(100 * (1 + n[0] / 100) * (1 - n[1] / 100) - 100, 6)
        return "No change" if not change else f"{abs(change):g}% {'increase' if change > 0 else 'decrease'}"
    if fn == "ratio":
        if "How much does B get" in text: return f"Rs {n[0] / (n[1] + n[2]) * n[2]:,.0f}"
        return f"Rs {n[2] / (n[1] - n[0]) * (n[0] + n[1]):,.0f}"
    if fn == "average":
        if "added" in text: return str(n[1 + 1] * (n[0] + 1) - n[0] * n[1])
        return str((n[0] * n[1] - n[2] + n[3]) // n[0])
    if fn == "work":
        a, b = n[0], n[1]
        return f"{round(1 / (1 / a + 1 / b))} days" if "together" in text else f"{round(1 / (1 / a - 1 / b))} hours"
    if fn == "train":
        return f"{round(n[0] / (n[1] / 3.6))} seconds" if "pole" in text else f"{round((n[0] + n[1]) / (n[2] / 3.6))} seconds"
    if fn == "boat":
        return f"{n[2] // (n[0] + n[1] if 'downstream' in text else n[0] - n[1])} hours"
    if fn == "interest":
        if "simple" in text: return f"Rs {n[0] * n[1] * n[2] / 100:,.0f}"
        total = n[0]
        for _ in range(2): total += total * n[1] / 100
        return f"Rs {total - n[0]:,.0f}"
    if fn == "profit":
        return f"{round(100 * (n[1] - n[0]) / n[0])}%" if "bought" in text else f"Rs {n[0] / (1 - n[1] / 100):,.0f}"
    if fn == "ages":
        return str(next(n[0] * x for x in range(1, 60) if n[0] * x + n[1] == 2 * (x + n[1])))
    if fn == "clock":
        h, m = map(int, re.search(r"(\d+):(\d\d)", text).groups())
        a = abs((h * 60 + m) * 0.5 - m * 6) % 360
        return f"{min(a, 360 - a):g} degrees"
    if fn == "factors":
        if "common factor" in text: return str(max(x for x in range(1, 500) if n[0] % x == n[1] % x == 0))
        t = next(x for x in range(1, 2000) if all(x % k == 0 for k in n[:3]))
        return f"{9 + t // 60}:{t % 60:02d}"
    if fn == "direction" and "straight line" in text:
        return f"{isqrt(n[0] ** 2 + n[1] ** 2)} km"
    if fn == "row" and "between" not in text:
        return str(n[0] + n[1] - 1)
    if fn == "weekday":
        days = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
        return days[(days.index(re.search(r"Today is (\w+)", text).group(1)) + n[0]) % 7]
    if fn == "ranking":
        pairs = re.findall(r"(\w+) is taller than (\w+)\.", text)
        people = sorted({x for p in pairs for x in p})
        fits = [o for o in permutations(people) if all(o.index(a) < o.index(b) for a, b in pairs)]
        assert len(fits) == 1
        o = fits[0]
        ask = re.search(r"Who is (.+)\?", text).group(1)
        return {"the tallest": o[0], "the shortest": o[-1], "the second tallest": o[1], "in the middle": o[len(o) // 2], "the second shortest": o[-2]}[ask]
    if fn == "table":
        rows = {k: NUM(v) for k, v in re.findall(r"(North|South|East|West): (.+)", text)}
        if "all four" in text: return str(sum(v[["Jan", "Feb", "Mar"].index(text.rstrip("?")[-3:])] for v in rows.values()))
        if "most" in text: return max(rows, key=lambda k: sum(rows[k]))
        a, _, c = rows[re.search(r"did (\w+) grow", text).group(1)]
        return f"{round(100 * (c / a - 1))}%"
    return None


SOLVED = {"percent", "ratio", "average", "work", "train", "boat", "interest", "profit", "ages", "clock", "factors", "direction", "row", "weekday", "ranking", "table"}


@pytest.mark.parametrize("make", [m for _, ms in aptitude.SECTIONS.values() for m in ms], ids=lambda m: m.__name__)
def test_generated_questions_are_right(make):
    checked = 0
    for level in (1, 2, 3, 4):
        for seed in range(250):
            topic, text, right, wrong, why = make(random.Random(seed), level)
            assert len(wrong) == 3 and len({right, *wrong}) == 4, text
            expected = _solve(make.__name__, text)
            if expected is not None:
                assert expected == right, text
                checked += 1
    assert (checked > 200) == (make.__name__ in SOLVED)


def test_written_questions_have_one_right_answer():
    assert all(len({w[3].lower(), *(x.lower() for x in w[4])}) == 4 for w in aptitude.WRITTEN)
    assert len({w[2] + w[3] for w in aptitude.WRITTEN}) == len(aptitude.WRITTEN)


def test_a_round_never_repeats_a_question():
    for section in aptitude.SECTIONS:
        for level in (1, 4):
            qs = aptitude.make(section, level, 30, random.Random(1))
            assert len({q["id"] for q in qs}) == len(qs) == 30


# -------------------------------------------------------------- practice
def _right(r):
    return [q["correct"] for q in PracticeRound.objects.get(pk=r["id"]).questions]


def _play(me, r, n_right):
    for i, right in enumerate(_right(r)):
        wrong = next(o for o in r["questions"][i]["options"] if o != right)
        assert me.post(f"/me/practice/{r['id']}/answer", {"index": i, "choice": right if i < n_right else wrong}).json()["saved"]
    return me.post(f"/me/practice/{r['id']}/finish").json()


@db
def test_a_round_hides_answers_until_it_is_over():
    me = Me()
    r = me.post("/me/practice", {"kind": "aptitude", "section": "quant", "count": 5}).json()
    assert r["total"] == 5 and r["seconds"] == 300 and 295 <= r["seconds_left"] <= 300
    assert set(r["questions"][0]) == {"text", "options", "topic"} and "items" not in r
    url = f"/me/practice/{r['id']}"
    assert "why" not in json.dumps(me.get(url).json())
    assert me.post(url + "/answer", {"index": 0, "choice": "not an option"}).status_code == 400
    assert me.post(url + "/answer", {"index": 9, "choice": None}).status_code == 400
    assert me.post("/me/practice", {"kind": "aptitude", "section": "quant", "count": 5}).json()["id"] == r["id"]  # still the same clock
    out = _play(me, r, 4)
    assert out["finished"] and out["correct"] == 4 and out["percent"] == 80 and out["items"][4]["ok"] is False and out["items"][4]["why"]
    assert me.post(url + "/answer", {"index": 4, "choice": out["items"][4]["correct"]}).json() == {"finished": True, "saved": False}
    assert me.get(url).json()["correct"] == 4


@db
def test_time_is_kept_by_the_server():
    me = Me()
    r = me.post("/me/practice", {"kind": "aptitude", "count": 5}).json()
    right = _right(r)
    me.post(f"/me/practice/{r['id']}/answer", {"index": 0, "choice": right[0]})
    PracticeRound.objects.update(started_at=timezone.now() - timedelta(seconds=400))
    late = me.post(f"/me/practice/{r['id']}/answer", {"index": 1, "choice": right[1]}).json()
    assert late == {"finished": True, "saved": False}
    out = me.get(f"/me/practice/{r['id']}").json()
    assert out["correct"] == 1 and out["used"] == 300
    # a round left open is closed the next time the page is opened
    r = me.post("/me/practice", {"kind": "aptitude", "count": 5}).json()
    PracticeRound.objects.filter(pk=r["id"]).update(started_at=timezone.now() - timedelta(days=2))
    assert me.get("/me/practice").json()["running"] is None


@db
def test_gym_levels_open_one_by_one_and_give_stars():
    me = Me()
    start = lambda n: me.post("/me/practice", {"kind": "gym", "level": n})
    assert start(2).status_code == 409 and start(41).status_code == 422
    r = start(1).json()
    skills = {q["topic"] for q in r["questions"]}
    assert r["total"] == 6 and skills & {"Python", "Git", "Linux", "Robotics", "SQL"}
    assert _play(me, r, 2)["stars"] == 0 and start(2).status_code == 409
    assert _play(me, start(1).json(), 3)["stars"] == 1
    assert _play(me, start(1).json(), 6)["stars"] == 3
    assert _play(me, start(1).json(), 3)["stars"] == 1  # a weaker repeat keeps the best result
    o = me.get("/me/practice").json()
    assert [l["stars"] for l in o["levels"][:2]] == [3, 0] and [l["open"] for l in o["levels"][:3]] == [True, True, False]
    assert o["next_level"] == 2 and o["stars"] == 3 and o["streak"] == 1 and o["practised_today"]
    earned = {b["name"] for b in o["badges"] if b["earned"]}
    assert {"First star", "Clean sweep"} <= earned and "Bronze finished" not in earned
    assert start(2).status_code == 200


@db
def test_gym_works_without_a_profile():
    me = Me("new@x.io", profile=None)
    r = me.post("/me/practice", {"kind": "gym", "level": 1}).json()
    assert r["total"] == 6
    assert me.get("/me/practice").json()["skills"] == []


def test_streak():
    d = date(2026, 3, 10)
    days = lambda *back: {d - timedelta(days=b) for b in back}
    assert practice.streak(set(), d) == (0, 0)
    assert practice.streak(days(0, 1, 2), d) == (3, 3)
    assert practice.streak(days(1, 2), d) == (2, 2)     # today is not over yet
    assert practice.streak(days(2, 3), d) == (0, 2)
    assert practice.streak(days(0, 5, 6, 7), d) == (1, 3)


@db
def test_streak_uses_the_users_own_time_zone():
    from datetime import datetime
    from datetime import timezone as tz

    from jobagent.api.views import save_setting
    me = Me()
    PracticeRound.objects.create(user=me.user, kind="gym", level=1, seconds=60, correct=1, questions=[], answers=[],
                                 finished_at=datetime(2026, 3, 9, 20, 0, tzinfo=tz.utc))
    assert practice._practice_days(me.user.id, practice._zone(me.user.id)) == {date(2026, 3, 10)}  # already tomorrow in India
    save_setting(me.user.id, "automation", {"timezone": "America/New_York"})
    assert practice._practice_days(me.user.id, practice._zone(me.user.id)) == {date(2026, 3, 9)}


# -------------------------------------------------------------- roadmaps
def test_roadmap_for_a_title():
    f = roadmaps.best_for
    assert f("Senior Data Analyst") == "data-analyst" and f("SRE") == "site-reliability-engineer" and f("Firmware Engineer II") == "embedded-engineer"
    assert f("Robotics Engineer") == "robotics-engineer" and f("DevOps Engineer") == "devops-engineer"
    assert f("Head Chef") is None and f("Engineer") is None and f("") is None


@db
def test_roadmap_progress_is_shared_between_roadmaps():
    me = Me()
    items = me.get("/me/roadmaps").json()
    assert items["suggested"][0] == "robotics-engineer"
    topic = roadmap_content.MODULES["git"]["topics"][0]["id"]
    assert me.put("/me/roadmaps/topic", {"topic": topic, "status": "done"}).status_code == 200
    done = {i["id"]: i["done"] for i in me.get("/me/roadmaps").json()["items"]}
    assert done["software-engineer"] == done["qa-engineer"] == 1 and done["civil-engineer"] == 0
    d = me.get("/me/roadmaps/software-engineer").json()
    assert d["done"] == 1 and d["next"]["stage"] == "Programming basics"
    assert me.put("/me/roadmaps/topic", {"topic": topic, "status": ""}).json()["status"] == "" and not RoadmapProgress.objects.exists()
    assert me.put("/me/roadmaps/topic", {"topic": "nope", "status": "done"}).status_code == 404
    assert me.put("/me/roadmaps/topic", {"topic": topic, "status": "x"}).status_code == 422
    assert me.get("/me/roadmaps/nope").status_code == 404


@db
def test_stage_check():
    me = Me()
    assert me.post("/me/roadmaps/check/hired").status_code == 404
    r = me.post("/me/roadmaps/check/git").json()
    assert r["total"] == 5 and {q["topic"] for q in r["questions"]} == {"Git"}
    out = _play(me, r, 4)
    assert out["passed"]
    stage = next(s for s in me.get("/me/roadmaps/software-engineer").json()["stages"] if s["id"] == "git")
    assert stage["check"] == {"best": 80, "passed": True} and stage["done"] == 0  # ticking topics off stays the user's choice


# ------------------------------------------------------------- one job
@db
def test_plan_for_one_job_grows_step_by_step():
    me = Me()
    m = me.match(1)
    url = f"/me/jobs/{m.id}/ready"
    plan = lambda: (p := me.get(url).json(), {s["key"]: s for s in p["steps"]})
    p, s = plan()
    assert p["ready"] == 0 and p["next"] == "resume" and p["job"]["url"].startswith("https://") and "not predict" in p["note"]
    assert [k["skill"] for k in s["learn"]["skills"]] == ["Kubernetes"] and s["learn"]["skills"][0]["stage"]["check"]

    doc = me.post("/me/documents", {"kind": "resume", "match_id": m.id, "use_ai": False}).json()
    assert plan()[1]["resume"]["percent"] == 50
    me.post(f"/me/documents/{doc['id']}/approve")
    p, s = plan()
    assert s["resume"]["percent"] == 100 and p["ready"] == 25 and p["next"] == "interview"

    me.put("/me/roadmaps/topic", {"topic": s["learn"]["skills"][0]["id"], "status": "learning"})
    assert plan()[1]["learn"]["percent"] == 50
    me.put("/me/roadmaps/topic", {"topic": s["learn"]["skills"][0]["id"], "status": "done"})
    _play(me, me.post("/me/practice", {"kind": "aptitude", "count": 5}).json(), 4)
    p, s = plan()
    assert s["learn"]["percent"] == s["aptitude"]["percent"] == 100 and p["ready"] == 70

    sess = me.post("/me/interviews", {"kind": "technical", "count": 3, "match_id": m.id}).json()
    from jobagent.models import InterviewSession
    for i, q in enumerate(InterviewSession.objects.get(pk=sess["id"]).questions):
        me.post(f"/me/interviews/{sess['id']}/answer", {"index": i, "answer": q["model"]})
    p, s = plan()
    assert s["interview"]["percent"] > 60 and p["ready"] > 85
    PracticeRound.objects.update(finished_at=timezone.now() - timedelta(days=90))
    assert plan()[1]["aptitude"]["percent"] == 0  # old practice stops counting


@db
def test_an_advert_without_known_skills_gives_no_free_points():
    me = Me()
    m = me.match(1, title="Helper", raw={"description": "Come and join us."})
    JobMatch.objects.filter(pk=m.pk).update(missing=[])
    p = me.get(f"/me/jobs/{m.id}/ready").json()
    learn = next(s for s in p["steps"] if s["key"] == "learn")
    assert p["ready"] == 0 and learn["percent"] is None and not learn["done"] and learn["weight"] == 0
    assert 99 <= sum(s["weight"] for s in p["steps"]) <= 101


@db
def test_a_new_search_keeps_jobs_the_user_is_preparing_for():
    from jobagent.api.views import _store_matches
    me = Me()
    a, b, c = me.match(1), me.match(2), me.match(3)
    me.post("/me/documents", {"kind": "resume", "match_id": a.id, "use_ai": False})
    me.post("/me/interviews", {"kind": "hr", "count": 3, "match_id": b.id})
    from django.db import transaction
    with transaction.atomic():
        _store_matches(me.user.id, {"results": [], "sources": [{"name": "x", "ok": True, "count": 0}]})
    assert [me.get(f"/me/jobs/{m.id}/ready").status_code for m in (a, b, c)] == [200, 200, 404]


# --------------------------------------------------------- resume fixes
def _resume(me, **edit):
    m = me.match(1)
    d = me.post("/me/documents", {"kind": "resume", "match_id": m.id, "use_ai": False}).json()
    if edit:
        d = me.put(f"/me/documents/{d['id']}", {"content": {**d["content"], **edit}}).json()
    return d


@db
def test_fixes_never_add_a_skill_without_confirmation():
    me = Me()
    d = _resume(me)
    url = f"/me/documents/{d['id']}"
    me.post(url + "/approve")
    fix = next(f for f in me.get(url + "/fixes").json()["fixes"] if f["kind"] == "keyword")
    assert fix["title"] == "Add Kubernetes" and fix["confirm"]
    assert me.post(url + "/fixes", {"ids": [fix["id"]]}).status_code == 400
    assert "Kubernetes" not in CareerDocument.objects.get().content["skills"] and CareerDocument.objects.get().approved_at
    r = me.post(url + "/fixes", {"ids": [fix["id"]], "confirmed": True}).json()
    assert "Kubernetes" in r["document"]["content"]["skills"] and "Kubernetes" in r["document"]["content"]["keywords"]["covered"]
    assert r["document"]["approved"] is False and fix["id"] not in [f["id"] for f in r["fixes"]]
    assert me.post(url + "/fixes", {"ids": [fix["id"]], "confirmed": True}).status_code == 409


@db
def test_wording_and_order_fixes_keep_every_fact():
    me = Me()
    lines = ["Attended meetings", "Responsible for managing 3 robots", "Helped build a dashboard"]
    d = _resume(me, experience=[{"heading": ["Acme"], "bullets": lines}], contact=["asha@x.io"], skills=["Python", "ROS", "python"])
    url = f"/me/documents/{d['id']}/fixes"
    fixes = me.get(url).json()["fixes"]
    assert {f["kind"] for f in fixes} == {"contact", "verb", "order", "repeat", "keyword"}
    assert not any("Helped" in (f["before"] or "") for f in fixes)  # "Built a dashboard" would claim more
    r = me.post(url, {"ids": [f["id"] for f in fixes if not f["confirm"]]}).json()
    c = r["document"]["content"]
    assert r["applied"] == 4 and c["experience"][0]["bullets"] == ["Managed 3 robots", "Attended meetings", "Helped build a dashboard"]
    assert c["skills"] == ["Python", "ROS"] and PROFILE["phone"] in c["contact"]
    assert [f["kind"] for f in r["fixes"]] == ["keyword"]


@db
def test_styles_share_the_same_text():
    me = Me()
    d = _resume(me)
    url = f"/me/documents/{d['id']}"
    styles = [s["key"] for s in me.get("/me/documents/styles").json()]
    assert len(styles) == 4
    plain = {re.sub(r"<style>.*?</style>|<[^>]+>", " ", me.get(f"{url}/preview?style={s}").json()["html"]) for s in styles}
    assert len(plain) == 1
    assert me.get(url + "/preview?style=nope").status_code == 400
    me.post(url + "/approve")
    from io import BytesIO

    from docx import Document
    text = {tuple(p.text for p in Document(BytesIO(me.get(f"{url}/export?format=docx&style={s}").content)).paragraphs) for s in styles}
    assert len(text) == 1 and "Asha Rao" in next(iter(text))
    assert me.get(url + "/export?format=docx&style=nope").status_code == 400


def test_html_styles_escape_text():
    for s in documents.STYLES:
        assert "<script>" not in documents.to_html("resume", {"name": "<script>x</script>", "skills": ["<script>"]}, s)


# ----------------------------------------------------------- follow-ups
@db
def test_follow_up_can_only_raise_the_score():
    from jobagent.models import InterviewSession
    me = Me()
    q = {"id": "t", "type": "technical", "skill": "X", "text": "What is a cache?", "hint": "", "model": "m",
         "points": [{"label": "Keeps a copy", "any": ["copy"]}, {"label": "Can be stale", "any": ["stale", "out of date"]}, {"label": "Expiry", "any": ["expir"]}]}
    s = InterviewSession.objects.create(user=me.user, kind="technical", questions=[q, q])
    url = f"/me/interviews/{s.id}"
    assert me.post(url + "/follow-up", {"index": 0, "answer": "x"}).status_code == 409  # nothing answered yet
    r = me.post(url + "/answer", {"index": 0, "answer": "It keeps a copy of data close by, so that reading the same thing again is much quicker."}).json()
    assert "can be stale" in r["follow_up"]
    assert me.post(url + "/follow-up", {"index": 0, "answer": " "}).status_code == 400
    better = me.post(url + "/follow-up", {"index": 0, "answer": "The copy can be out of date, so every entry should expire after a set time."}).json()
    assert better["feedback"]["score"] > better["before"] == r["feedback"]["score"] and not better["feedback"]["missing"]
    assert me.post(url + "/follow-up", {"index": 0, "answer": "again"}).status_code == 409
    r = me.post(url + "/answer", {"index": 1, "answer": "It keeps a copy of data close by, so that reading the same thing again is much quicker."}).json()
    worse = me.post(url + "/follow-up", {"index": 1, "answer": "Maybe, I guess, I am not sure about it, or something."}).json()
    assert worse["feedback"]["score"] == worse["before"]
    items = me.get(url + "/report").json()["items"]
    assert items[0]["follow_up"]["answer"].startswith("The copy")


@db
def test_no_follow_up_after_a_full_answer_or_an_empty_one():
    me = Me()
    from jobagent.models import InterviewSession
    s = me.post("/me/interviews", {"kind": "technical", "count": 3}).json()
    q = InterviewSession.objects.get(pk=s["id"]).questions[0]
    r = me.post(f"/me/interviews/{s['id']}/answer", {"index": 0, "answer": q["model"]}).json()
    assert r["feedback"]["score"] < 75 or r["follow_up"] is None
    assert me.post(f"/me/interviews/{s['id']}/answer", {"index": 1, "answer": ""}).json()["follow_up"] is None
