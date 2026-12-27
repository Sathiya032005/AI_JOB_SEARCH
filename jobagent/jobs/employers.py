"""Openings from the public job boards of the employers in companies.DIRECTORY, read once a day and searched locally.

Only the official Greenhouse, Lever, Ashby and SmartRecruiters APIs are used. Employers publish these for reuse.
Turn it off with JOBAGENT_EMPLOYER_JOBS=0."""
from __future__ import annotations

import asyncio
import logging
import os
import re
from datetime import timedelta

import httpx
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import connection, transaction
from django.db.models import F, Q
from django.utils import timezone

from ..models import EmployerBoard, EmployerJob
from . import jobsearch
from .companies import DIRECTORY
from .matching import CITY_SYNONYMS, INDIAN_PLACES

log = logging.getLogger("jobagent.employers")

EVERY = timedelta(hours=20)       # a board is read again after this
RETRY = timedelta(hours=2)        # after a failure
PER_BOARD = 1500                  # the newest ones on very large boards
TEXT = 3000                       # characters of description kept
BATCH = 12                        # boards read in one go, so other scheduled work is not held up
BOARD_TIMEOUT = 90
POOL = 250                        # openings handed to the ranking for one search


def enabled() -> bool:
    return os.getenv("JOBAGENT_EMPLOYER_JOBS", "1").strip() != "0"


def boards() -> dict[str, tuple[str, str, str]]:
    """{'greenhouse:acme': (name, kind, slug)} for every employer whose board can be read."""
    found = {}
    for d in DIRECTORY:
        if b := jobsearch.parse_board(d["careers_url"]):
            found[f"{b[0]}:{b[1]}"] = (d["name"], *b)
    return found


def _sync_list() -> None:
    """Make the table match the directory."""
    want = boards()
    have = set(EmployerBoard.objects.values_list("key", flat=True))
    EmployerBoard.objects.bulk_create([EmployerBoard(key=k, name=v[0]) for k, v in want.items() if k not in have], ignore_conflicts=True)
    EmployerBoard.objects.exclude(key__in=want).delete()


def due(now=None):
    now = now or timezone.now()
    return EmployerBoard.objects.filter(Q(refreshed_at=None) | Q(refreshed_at__lt=now - EVERY)).filter(
        Q(tried_at=None) | Q(tried_at__lt=now - RETRY))


async def _read(kind: str, slug: str) -> list[jobsearch.Posting]:
    async with httpx.AsyncClient(timeout=60, follow_redirects=True, headers={"User-Agent": jobsearch.USER_AGENT}) as client:
        try:
            return await asyncio.wait_for(jobsearch.company_board(client, kind, slug), BOARD_TIMEOUT)
        finally:  # these answers are large and are stored, so they must not sit in the search cache too
            for key in [k for k in jobsearch._cache if f"/{slug}" in k]:
                jobsearch._cache.pop(key, None)


@transaction.atomic
def store(board: EmployerBoard, postings: list[jobsearch.Posting]) -> int:
    clean = lambda v, n: str(v or "").replace("\x00", "")[:n]
    rows, seen = [], set()
    for p in sorted(postings, key=lambda p: p.posted or "", reverse=True):
        url = jobsearch.safe_url(p.url)
        if not url or url in seen or not (p.title or "").strip():
            continue
        seen.add(url)
        rows.append(EmployerJob(board=board, url=url[:2000], title=clean(p.title, 300), company=board.name, location=clean(p.location, 500),
                                remote=bool(p.remote), posted=clean(p.posted, 10), description=clean(p.description, TEXT),
                                tags=[clean(t, 60) for t in p.tags or []][:10]))
        if len(rows) == PER_BOARD:
            break
    board.jobs.all().delete()
    EmployerJob.objects.bulk_create(rows, batch_size=300)
    board.jobs.update(search=SearchVector("title", weight="A", config="simple") + SearchVector("company", weight="B", config="simple")
                      + SearchVector("description", weight="D", config="simple"))
    board.total, board.refreshed_at, board.error = len(rows), timezone.now(), ""
    board.save(update_fields=["total", "refreshed_at", "error"])
    return len(rows)


def refresh(limit: int = BATCH) -> int:
    """Read the boards that are due, one after another. Returns how many were read."""
    if not enabled():
        return 0
    _sync_list()
    known, done = boards(), 0
    for board in list(due().order_by(F("refreshed_at").asc(nulls_first=True), "id")[:limit]):
        # Claiming the row means two processes never read the same board.
        before = Q(tried_at=board.tried_at) if board.tried_at else Q(tried_at=None)
        if board.key not in known or not EmployerBoard.objects.filter(before, pk=board.pk).update(tried_at=timezone.now()):
            continue
        name, kind, slug = known[board.key]
        try:
            postings = asyncio.run(_read(kind, slug))
            if postings or not board.total:
                store(board, postings)
            else:  # a board that suddenly looks empty is more often a fault than the truth: check again before believing it
                EmployerBoard.objects.filter(pk=board.pk).update(error="empty", total=0)
            done += 1
        except Exception as e:  # noqa: BLE001 - one employer must not stop the others
            log.warning("employer board %s failed: %s", board.key, type(e).__name__)
            EmployerBoard.objects.filter(pk=board.pk).update(error=type(e).__name__[:60])
    return done


def status() -> dict:
    rows = list(EmployerBoard.objects.values_list("total", "refreshed_at"))
    read = [at for _, at in rows if at]
    return {"enabled": enabled(), "jobs": sum(n for n, at in rows if at), "companies": len(read), "waiting": len(rows) - len(read),
            "updated_at": max(read, default=None)}


# ---------------------------------------------------------------- searching
def _tsquery(words: list[str], title_only: bool = False) -> SearchQuery | None:
    """Every word must appear; 'robot' also finds 'robotics'. Words with symbols (c++, c#) are left to the later check."""
    safe = [w for w in words if re.fullmatch(r"[a-z0-9]+", w)]
    if not safe:
        return None
    return SearchQuery(" & ".join(f"{w}:*{'A' if title_only else ''}" for w in safe), search_type="raw", config="simple")


_COMMON = set("senior junior lead principal staff engineer developer analyst manager specialist associate executive the and of for in".split())


def _near(where: str | None) -> Q | None:
    if not where:
        return None
    mine = where.lower().strip()
    names = {mine} | next((set(g) for g in CITY_SYNONYMS if mine in g), set())
    if mine in INDIAN_PLACES:
        names |= {"india"}
    q = Q(remote=True)
    for n in names:
        q |= Q(location__icontains=n)
    return q


def find(terms: list[str], titles: list[str], where: str | None) -> list[jobsearch.Posting]:
    """Candidates for one search: openings near the user first, then the rest. The normal ranking scores them afterwards."""
    if terms:
        query = _tsquery(terms)
    else:
        query = None
        for t in titles[:3]:
            words = [w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 1]
            special = [w for w in words if w not in _COMMON] or words
            one = _tsquery(special, title_only=True)
            query = one if query is None else (query | one) if one else query
    if query is None:
        return []
    rows = EmployerJob.objects.filter(search=query).annotate(rank=SearchRank(F("search"), query)).order_by("-rank", "-posted", "id")
    near = _near(where)
    picked = list(rows.filter(near)[:POOL]) if near is not None else []
    ids = {r.id for r in picked}
    picked += [r for r in rows[:POOL] if r.id not in ids]
    return [jobsearch.Posting(f"{r.company} careers", r.title, r.company, r.url, r.location, r.description, r.remote, r.posted, tags=list(r.tags or []))
            for r in picked]


async def source(c, terms: list[str]) -> list[jobsearch.Posting]:
    def run():
        try:
            return find(terms, c.titles, c.location)
        finally:
            connection.close()  # this thread is not one Django manages
    return await asyncio.to_thread(run)
