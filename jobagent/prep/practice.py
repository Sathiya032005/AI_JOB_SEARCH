"""Timed practice: aptitude rounds, the 40-level interview gym and quick checks for roadmap stages.

The server keeps the clock and the answers. The right options leave the server only after a round is over."""
from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from ..models import InterviewSession, PracticeRound, User
from . import aptitude, quiz_bank
from .roadmap_content import MODULES

SEASONS = ("Bronze", "Silver", "Gold", "Platinum")
LEVELS = 40
PER_LEVEL = 6
CHECK_SIZE = 5
PASS = 80                      # percent needed in a stage check
GRACE = 5                      # seconds, for a slow connection
MAX_ROUNDS = 3000
SECONDS = {1: 70, 2: 65, 3: 60, 4: 55}  # per question, by season
_DEPTH = max(len(v) for v in quiz_bank.TECH.values())


class PracticeError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def season(level: int) -> int:
    """1 to 4."""
    return min(4, (level - 1) // 10 + 1)


def stars_for(correct: int, total: int) -> int:
    share = 100 * correct / total if total else 0
    return 3 if share == 100 else 2 if share >= 75 else 1 if share >= 50 else 0


# ------------------------------------------------------------- questions
def _tech(skill: str, rng: random.Random) -> list[dict]:
    out = []
    for q in quiz_bank.TECH.get(skill, []):
        out.append({**q, "section": "tech", "options": rng.sample(q["options"], 4)})
    rng.shuffle(out)
    return out


def my_skills(profile: dict) -> list[str]:
    """The user's skills that have questions, e.g. PostgreSQL counts as SQL."""
    from .interview import _bank_skill, _profile_skills
    names = [_bank_skill(s) or s for s in _profile_skills(profile)]
    return [s for s in dict.fromkeys(names) if s in quiz_bank.TECH]


def _aptitude(section: str, level: int, n: int, rng, seen) -> list[dict]:
    if section != "mixed":
        return aptitude.make(section, level, n, rng, seen)
    order = ("quant", "reasoning", "verbal", "quant", "data")
    want = [order[i % len(order)] for i in range(n)]
    pools = {s: iter(aptitude.make(s, level, want.count(s), rng, seen)) for s in set(want)}
    return [next(pools[s]) for s in want]


def _gym(level: int, skills: list[str], rng, seen) -> list[dict]:
    """Half aptitude, half questions on the user's own skills. Without usable skills it is all aptitude."""
    tech = []
    if skills:
        pools = [_tech(s, rng) for s in rng.sample(skills, len(skills))]
        flat = [q for i in range(_DEPTH) for p in pools for q in p[i:i + 1]]
        tech = sorted(flat, key=lambda q: q["id"] in seen)[:PER_LEVEL // 2]
    out = tech + _aptitude("mixed", season(level), PER_LEVEL - len(tech), rng, seen)
    rng.shuffle(out)
    return out




# ---------------------------------------------------------------- rounds
def _over(r: PracticeRound, now=None) -> bool:
    return r.finished_at is not None or (now or timezone.now()) > r.started_at + timedelta(seconds=r.seconds + GRACE)


def _close(r: PracticeRound) -> None:
    ends = r.started_at + timedelta(seconds=r.seconds)
    r.correct = sum(a == q["correct"] for q, a in zip(r.questions, r.answers))
    r.stars = stars_for(r.correct, len(r.questions))
    r.finished_at = min(timezone.now(), ends)
    r.save(update_fields=["correct", "stars", "finished_at"])


def _close_expired(uid: int) -> None:
    """A round whose time ran out while the page was closed still counts."""
    for r in PracticeRound.objects.filter(user_id=uid, finished_at=None).order_by("id")[:20]:
        if _over(r):
            _close(r)


def _seen(uid: int) -> set[str]:
    rows = PracticeRound.objects.filter(user_id=uid).order_by("-id").values_list("questions", flat=True)[:12]
    return {q["id"] for qs in rows for q in qs}


def _open(uid: int, kind: str, topic: str, level: int, questions: list[dict], seconds: int) -> dict:
    r = PracticeRound.objects.create(user_id=uid, kind=kind, topic=topic, level=level, questions=questions,
                                     answers=[None] * len(questions), seconds=seconds)
    return state(r)


def _resume(uid: int, kind: str, topic: str, level: int) -> dict | None:
    """The same round again if it is still running, so reloading the page can't restart the clock."""
    _close_expired(uid)
    if PracticeRound.objects.filter(user_id=uid).count() >= MAX_ROUNDS:
        raise PracticeError(400, f"You can keep up to {MAX_ROUNDS} practice rounds")
    r = PracticeRound.objects.filter(user_id=uid, kind=kind, topic=topic, level=level, finished_at=None).order_by("-id").first()
    return state(r) if r else None


def start_aptitude(uid: int, section: str, count: int, level: int, rng: random.Random | None = None) -> dict:
    if section != "mixed" and section not in aptitude.SECTIONS:
        raise PracticeError(400, "Unknown section")
    if r := _resume(uid, "aptitude", section, level):
        return r
    qs = _aptitude(section, level, count, rng or random.Random(), _seen(uid))
    return _open(uid, "aptitude", section, level, qs, len(qs) * 60)


def start_level(uid: int, level: int, rng: random.Random | None = None) -> dict:
    if not 1 <= level <= LEVELS:
        raise PracticeError(404, "There is no such level")
    if r := _resume(uid, "gym", "", level):
        return r
    if level > 1 and not PracticeRound.objects.filter(user_id=uid, kind="gym", level=level - 1, stars__gte=1).exists():
        raise PracticeError(409, f"Earn a star on level {level - 1} first")
    profile = User.objects.values_list("profile", flat=True).get(pk=uid) or {}
    qs = _gym(level, my_skills(profile), rng or random.Random(), _seen(uid))
    return _open(uid, "gym", "", level, qs, len(qs) * SECONDS[season(level)])


def start_check(uid: int, module: str, skill: str, rng: random.Random | None = None) -> dict:
    if r := _resume(uid, "check", module, 0):
        return r
    qs = _tech(skill, rng or random.Random())[:CHECK_SIZE]
    return _open(uid, "check", module, 0, qs, len(qs) * 60)


def _get(uid: int, round_id: int, lock: bool = False) -> PracticeRound:
    rows = PracticeRound.objects.select_for_update() if lock else PracticeRound.objects
    r = rows.filter(pk=round_id, user_id=uid).first()
    if r is None:
        raise PracticeError(404, "Practice round not found")
    return r


def _stage(r: PracticeRound) -> str | None:
    return MODULES[r.topic]["title"] if r.kind == "check" and r.topic in MODULES else None


def state(r: PracticeRound) -> dict:
    left = r.seconds - (timezone.now() - r.started_at).total_seconds()
    done = r.finished_at is not None
    out = {"id": r.id, "kind": r.kind, "topic": r.topic, "stage": _stage(r), "level": r.level, "total": len(r.questions), "seconds": r.seconds,
           "seconds_left": 0 if done else max(0, round(left)), "finished": done, "answers": r.answers}
    if not done:
        out["questions"] = [{"text": q["text"], "options": q["options"], "topic": q["topic"]} for q in r.questions]
        return out
    out.update(correct=r.correct, stars=r.stars, percent=round(100 * r.correct / len(r.questions)) if r.questions else 0,
               passed=100 * r.correct >= PASS * len(r.questions), used=round((r.finished_at - r.started_at).total_seconds()),
               items=[{"text": q["text"], "topic": q["topic"], "options": q["options"], "correct": q["correct"], "chosen": a, "ok": a == q["correct"], "why": q["why"]}
                      for q, a in zip(r.questions, r.answers)])
    return out


def get(uid: int, round_id: int) -> dict:
    with transaction.atomic():
        r = _get(uid, round_id, lock=True)
        if r.finished_at is None and _over(r):
            _close(r)
    return state(r)


@transaction.atomic
def answer(uid: int, round_id: int, index: int, choice: str | None) -> dict:
    """Save one answer. It can be changed until the round is over."""
    r = _get(uid, round_id, lock=True)
    if _over(r):
        if r.finished_at is None:
            _close(r)
        return {"finished": True, "saved": False}
    if index >= len(r.questions):
        raise PracticeError(400, "There is no such question")
    if choice is not None and choice not in r.questions[index]["options"]:
        raise PracticeError(400, "Choose one of the options")
    r.answers[index] = choice
    r.save(update_fields=["answers"])
    return {"finished": False, "saved": True}


@transaction.atomic
def finish(uid: int, round_id: int) -> dict:
    r = _get(uid, round_id, lock=True)
    if r.finished_at is None:
        _close(r)
    return state(r)


# -------------------------------------------------------------- progress
def _zone(uid: int):
    from ..api.views import user_settings
    from ..background.automation import config, zone
    return zone(config(user_settings(uid))["timezone"])


def streak(days: set[date], today: date) -> tuple[int, int]:
    """(running now, longest). A streak survives until the end of the day after the last practice."""
    longest = run = 0
    for d in sorted(days):
        run = run + 1 if d - timedelta(days=1) in days else 1
        longest = max(longest, run)
    at = today if today in days else today - timedelta(days=1)
    now = 0
    while at in days:
        now, at = now + 1, at - timedelta(days=1)
    return now, longest


def _practice_days(uid: int, zi) -> set[date]:
    rounds = PracticeRound.objects.filter(user_id=uid, finished_at__isnull=False, correct__gt=0).values_list("finished_at", flat=True)
    talks = InterviewSession.objects.filter(user_id=uid, finished_at__isnull=False).exclude(answers=[]).values_list("finished_at", flat=True)
    return {t.astimezone(zi).date() for t in [*rounds, *talks]}


def _badges(best: dict[int, int], longest: int, right: int, sections: dict[str, dict]) -> list[dict]:
    strong = [s for s in aptitude.SECTIONS if s in sections and sections[s]["percent"] >= 80 and sections[s]["asked"] >= 10]
    rows = [("First star", "Earn a star on any level", max(best.values(), default=0), 1),
            ("Clean sweep", "Get every question right on a level", max(best.values(), default=0) // 3, 1)]
    rows += [(f"{name} finished", f"Earn a star on all ten {name} levels", sum(best.get(l, 0) > 0 for l in range(10 * i + 1, 10 * i + 11)), 10)
             for i, name in enumerate(SEASONS)]
    rows += [("One week", "Practise 7 days in a row", longest, 7), ("One month", "Practise 30 days in a row", longest, 30),
             ("Hundred right", "Answer 100 questions correctly", right, 100),
             ("All-rounder", "Reach 80% in every aptitude section, with at least 10 questions each", len(strong), len(aptitude.SECTIONS))]
    return [{"name": n, "how": how, "have": min(have, need), "need": need, "earned": have >= need} for n, how, have, need in rows]


def overview(uid: int) -> dict:
    _close_expired(uid)
    zi = _zone(uid)
    now = timezone.now()
    today = now.astimezone(zi).date()
    best: dict[int, int] = {}
    for level, stars in PracticeRound.objects.filter(user_id=uid, kind="gym", finished_at__isnull=False).values_list("level", "stars"):
        best[level] = max(best.get(level, 0), stars)
    days = _practice_days(uid, zi)
    current, longest = streak(days, today)

    names = {k: v[0] for k, v in aptitude.SECTIONS.items()} | {"tech": "Technical"}
    sections, topics = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    recent = PracticeRound.objects.filter(user_id=uid, finished_at__isnull=False).order_by("-id")
    for qs, answers in recent.values_list("questions", "answers")[:150]:
        for q, a in zip(qs, answers):
            if a is not None:  # what was never reached says nothing about the topic
                for box, key in ((sections, q["section"]), (topics, q["topic"])):
                    box[key][0] += a == q["correct"]
                    box[key][1] += 1
    right = PracticeRound.objects.filter(user_id=uid).aggregate(n=Sum("correct"))["n"] or 0
    share = lambda v: {"percent": round(100 * v[0] / v[1]), "asked": v[1]}
    per = {k: share(v) for k, v in sections.items()}
    weak = sorted((share(v)["percent"], -v[1], k) for k, v in topics.items() if v[1] >= 3)
    unlocked = next((l for l in range(1, LEVELS + 1) if not best.get(l)), LEVELS)
    return {
        "levels": [{"level": l, "season": SEASONS[season(l) - 1], "stars": best.get(l, 0), "open": l <= unlocked} for l in range(1, LEVELS + 1)],
        "next_level": unlocked, "stars": sum(best.values()), "max_stars": LEVELS * 3,
        "streak": current, "longest_streak": longest, "practised_today": today in days,
        "week": [{"date": (d := today - timedelta(days=6 - i)).isoformat(), "done": d in days} for i in range(7)],
        "badges": _badges(best, longest, right, per), "right_answers": right,
        "sections": [{"key": k, "name": names[k], **per.get(k, {"percent": None, "asked": 0})} for k in names],
        "weakest": [{"topic": k, "percent": p} for p, _, k in weak if p < 70][:4],
        "recent": [{"id": r.id, "kind": r.kind, "topic": r.topic, "stage": _stage(r), "level": r.level, "correct": r.correct, "total": len(r.answers), "stars": r.stars, "finished_at": r.finished_at}
                   for r in recent.defer("questions")[:8]],
        "running": next(({"id": r.id, "kind": r.kind, "topic": r.topic, "stage": _stage(r), "level": r.level} for r in PracticeRound.objects.filter(user_id=uid, finished_at=None).order_by("-id")[:1]), None),
        "sections_available": [{"key": "mixed", "name": "Mixed"}] + [{"key": k, "name": v[0]} for k, v in aptitude.SECTIONS.items()],
        "skills": my_skills(User.objects.values_list("profile", flat=True).get(pk=uid) or {})[:12],
    }
