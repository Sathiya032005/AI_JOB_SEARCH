"""Learning roadmaps with progress, and the skill list for one job. The content is in roadmap_content.py."""
from __future__ import annotations

import re

from django.db import transaction
from django.utils import timezone

from ..career import skillgap
from ..jobs.matching import title_similarity
from ..models import PracticeRound, RoadmapProgress, User
from .practice import PASS
from .roadmap_content import ALIASES, MODULES, ROADMAPS, TOPICS

MAX_TOPICS = 1000
SKILL = "skill."  # topics for one skill that a job asks for, e.g. "skill.docker"


class RoadmapError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _progress(uid: int) -> dict[str, str]:
    return dict(RoadmapProgress.objects.filter(user_id=uid).values_list("topic", "status"))


def _count(stages: list[str], mine: dict[str, str]) -> tuple[int, int]:
    ids = [t["id"] for m in stages for t in MODULES[m]["topics"]]
    return sum(mine.get(t) == "done" for t in ids), len(ids)


def best_for(title: str) -> str | None:
    """The roadmap that fits a job title, or None."""
    best, top = None, 0.0
    for rid, r in ROADMAPS.items():
        fit = max(title_similarity([name], title) for name in (r["title"], *ALIASES.get(rid, [])))
        # Titles share words such as "engineer", so a close name must also be in the same field.
        if fit > top and any(skillgap._same_field(name, title) for name in (r["title"], *ALIASES.get(rid, []))):
            best, top = rid, fit
    return best if top >= 0.6 else None


def suggested(profile: dict) -> list[str]:
    titles = profile.get("job_titles") or []
    titles = titles.split(",") if isinstance(titles, str) else titles
    return list(dict.fromkeys(r for t in titles[:5] if (r := best_for(str(t)))))


def listing(uid: int) -> dict:
    mine = _progress(uid)
    profile = User.objects.values_list("profile", flat=True).get(pk=uid) or {}
    mark = suggested(profile)
    items = []
    for rid, r in ROADMAPS.items():
        done, total = _count(r["stages"], mine)
        items.append({"id": rid, "title": r["title"], "field": r["field"], "summary": r["summary"], "stages": len(r["stages"]), "topics": total, "done": done,
                      "hours": sum(MODULES[m]["hours"] for m in r["stages"]), "suggested": rid in mark, "also": ALIASES.get(rid, [])})
    return {"items": items, "suggested": mark}


def detail(uid: int, rid: str) -> dict:
    r = ROADMAPS.get(rid)
    if r is None:
        raise RoadmapError(404, "Roadmap not found")
    mine = _progress(uid)
    passed = {}
    for topic, correct, qs in PracticeRound.objects.filter(user_id=uid, kind="check", finished_at__isnull=False).values_list("topic", "correct", "answers"):
        passed[topic] = max(passed.get(topic, 0), round(100 * correct / max(1, len(qs))))
    stages, first = [], None
    for m in r["stages"]:
        s = MODULES[m]
        done, total = _count([m], mine)
        stages.append({"id": m, "title": s["title"], "hours": s["hours"], "link": s["link"], "done": done, "total": total,
                       "check": {"best": passed.get(m), "passed": passed.get(m, 0) >= PASS} if s["quiz"] else None,
                       "topics": [{**t, "status": mine.get(t["id"], "")} for t in s["topics"]]})
        if first is None and done < total:
            t = next(t for t in s["topics"] if mine.get(t["id"]) != "done")
            first = {"stage": s["title"], "topic": t["title"], "id": t["id"]}
    done, total = _count(r["stages"], mine)
    return {"id": rid, "title": r["title"], "field": r["field"], "summary": r["summary"], "hours": sum(MODULES[m]["hours"] for m in r["stages"]),
            "done": done, "topics": total, "next": first, "stages": stages,
            "note": "Hours are a rough guess for a beginner. Skip what you already know."}


def set_topic(uid: int, topic: str, status: str) -> dict:
    if topic not in TOPICS and not re.fullmatch(re.escape(SKILL) + r"[a-z0-9][a-z0-9+#.-]{0,50}", topic):
        raise RoadmapError(404, "Topic not found")
    if not status:
        RoadmapProgress.objects.filter(user_id=uid, topic=topic).delete()
    else:
        with transaction.atomic():
            if RoadmapProgress.objects.filter(user_id=uid).count() >= MAX_TOPICS:
                raise RoadmapError(400, f"You can track up to {MAX_TOPICS} topics")
            RoadmapProgress.objects.update_or_create(user_id=uid, topic=topic, defaults={"status": status, "updated_at": timezone.now()})
    return {"topic": topic, "status": status}


def module_quiz(module: str) -> str:
    m = MODULES.get(module)
    if m is None or not m["quiz"]:
        raise RoadmapError(404, "There is no check for this stage")
    return m["quiz"]


# --------------------------------------------------------------- one job
def skill_topic(skill: str) -> str:
    return SKILL + re.sub(r"[^a-z0-9+#.]+", "-", skill.lower()).strip("-")[:50]


def for_job(uid: int, title: str, missing: list[str]) -> dict:
    """What to learn for one job: each missing skill, with the stage that teaches it when there is one."""
    from .interview import _bank_skill
    mine = _progress(uid)
    rid = best_for(title)
    skills = []
    for s in missing[:8]:
        bank = _bank_skill(s) or s
        # A stage counts as teaching the skill only when it is about that very skill, not a relative of it.
        module = next((m for m in (ROADMAPS[rid]["stages"] if rid else []) if MODULES[m]["quiz"] == s), None) or next((k for k, m in MODULES.items() if m["quiz"] == s), None)
        near = next((k for k, m in MODULES.items() if m["quiz"] == bank), None)
        learn, project = skillgap.LEARN.get(s.lower(), (f"The basics of {s}, from its official guide or a beginner course", f"Something small and finished that uses {s}"))
        tid = skill_topic(s)
        status = mine.get(tid, "")
        if module and status != "done":
            done, total = _count([module], mine)
            status = "done" if done == total else "learning" if done else status
        show = MODULES[module or near] if module or near else None
        skills.append({"id": tid, "skill": s, "learn": learn, "project": project, "status": status, "link": show["link"] if show else None,
                       "stage": {"id": show["id"], "title": show["title"], "check": bool(show["quiz"])} if show else None})
    return {"roadmap": {"id": rid, "title": ROADMAPS[rid]["title"]} if rid else None, "skills": skills, "more": max(0, len(missing) - 8)}
