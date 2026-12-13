"""Find jobs through public job APIs, and build search links for the job boards.

Only published APIs are called. LinkedIn, Naukri, Indeed and the other boards forbid
automated access, so for those the user gets a ready-made search link to open."""
from __future__ import annotations

import asyncio
import html
import logging
import re
import time
from dataclasses import dataclass, field
from urllib.parse import quote, quote_plus, urlsplit

import httpx

from .config import settings
from .matching import Candidate, score_job

log = logging.getLogger("jobagent.search")

USER_AGENT = "JobPilot/1.0 (personal job search)"
CACHE_SECONDS = 3600  # the free APIs ask callers not to poll them often
_cache: dict[str, tuple[float, object]] = {}


@dataclass
class Posting:
    source: str
    title: str
    company: str
    url: str
    location: str = ""
    description: str = ""
    remote: bool = False
    posted: str = ""
    salary: str = ""
    tags: list[str] = field(default_factory=list)


def plain(text: str | None) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"(?i)<(br|/p|/li|/h\d)[^>]*>", "\n", text)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def safe_url(url: str | None) -> str | None:
    """Links come from third parties and are shown to the user: allow web addresses only."""
    url = (url or "").strip()
    p = urlsplit(url)
    return url if p.scheme in ("http", "https") and p.netloc else None


async def _get_json(client: httpx.AsyncClient, url: str, params: dict | None = None):
    key = f"{url}?{sorted((params or {}).items())}"
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    r = await client.get(url, params=params)
    r.raise_for_status()
    data = r.json()
    _cache[key] = (time.time(), data)
    return data


# ----------------------------------------------------------------- sources
async def remotive(client, c: Candidate, prefs) -> list[Posting]:
    out = []
    for q in c.titles[:2] or c.skills[:2]:
        data = await _get_json(client, "https://remotive.com/api/remote-jobs", {"search": q, "limit": 50})
        out += [Posting("Remotive", j.get("title", ""), j.get("company_name", ""), j.get("url", ""),
                        j.get("candidate_required_location", ""), plain(j.get("description")), True,
                        (j.get("publication_date") or "")[:10], j.get("salary") or "", j.get("tags") or [])
                for j in data.get("jobs", [])]
    return out


async def arbeitnow(client, c: Candidate, prefs) -> list[Posting]:
    data = await _get_json(client, "https://www.arbeitnow.com/api/job-board-api")
    return [Posting("Arbeitnow", j.get("title", ""), j.get("company_name", ""), j.get("url", ""),
                    j.get("location", ""), plain(j.get("description")), bool(j.get("remote")),
                    time.strftime("%Y-%m-%d", time.gmtime(j["created_at"])) if j.get("created_at") else "",
                    tags=j.get("tags") or [])
            for j in data.get("data", [])]


async def jobicy(client, c: Candidate, prefs) -> list[Posting]:
    data = await _get_json(client, "https://jobicy.com/api/v2/remote-jobs", {"count": 100})
    return [Posting("Jobicy", html.unescape(j.get("jobTitle", "")), html.unescape(j.get("companyName", "")),
                    j.get("url", ""), j.get("jobGeo", ""), plain(j.get("jobDescription") or j.get("jobExcerpt")), True,
                    (j.get("pubDate") or "")[:10],
                    f"{j['salaryMin']}-{j.get('salaryMax')} {j.get('salaryCurrency', '')}" if j.get("salaryMin") else "",
                    j.get("jobIndustry") or [])
            for j in data.get("jobs", [])]


async def remoteok(client, c: Candidate, prefs) -> list[Posting]:
    data = await _get_json(client, "https://remoteok.com/api")
    return [Posting("Remote OK", j.get("position", ""), j.get("company", ""), j.get("url", ""),
                    j.get("location", ""), plain(j.get("description")), True, (j.get("date") or "")[:10],
                    tags=j.get("tags") or [])
            for j in data if isinstance(j, dict) and j.get("position")]


async def adzuna(client, c: Candidate, prefs) -> list[Posting]:
    out = []
    country = settings.adzuna_country
    where = c.location if c.location and c.location.lower() != "india" else ""
    for q in c.titles[:3] or c.skills[:2]:
        data = await _get_json(client, f"https://api.adzuna.com/v1/api/jobs/{country}/search/1", {
            "app_id": settings.adzuna_app_id, "app_key": settings.adzuna_app_key, "what": q, "where": where,
            "results_per_page": 50, "content-type": "application/json"})
        for j in data.get("results", []):
            loc = (j.get("location") or {}).get("display_name", "")
            if country == "in" and "india" not in loc.lower():
                loc = f"{loc}, India" if loc else "India"
            out.append(Posting("Adzuna", plain(j.get("title")), (j.get("company") or {}).get("display_name", ""),
                               j.get("redirect_url", ""), loc, plain(j.get("description")),
                               posted=(j.get("created") or "")[:10]))
    return out


async def google_jobs(client, c: Candidate, prefs) -> list[Posting]:
    out = []
    for q in c.titles[:2] or c.skills[:1]:
        data = await _get_json(client, "https://serpapi.com/search.json", {
            "engine": "google_jobs", "q": f"{q} {c.location or ''}".strip(), "api_key": settings.serpapi_key})
        for j in data.get("jobs_results", []):
            options = j.get("apply_options") or []
            ext = j.get("detected_extensions") or {}
            out.append(Posting("Google Jobs", j.get("title", ""), j.get("company_name", ""),
                               options[0].get("link", "") if options else j.get("share_link", ""),
                               j.get("location", ""), plain(j.get("description")),
                               bool(ext.get("work_from_home")), ext.get("posted_at", ""), ext.get("salary", "")))
    return out


# ------------------------------------------------- company career boards
def parse_board(url: str) -> tuple[str, str] | None:
    """'https://job-boards.greenhouse.io/acme' -> ('greenhouse', 'acme')."""
    p = urlsplit(url.strip())
    host, parts = p.netloc.lower(), [x for x in p.path.split("/") if x]
    kind = {"boards.greenhouse.io": "greenhouse", "job-boards.greenhouse.io": "greenhouse",
            "jobs.lever.co": "lever", "jobs.ashbyhq.com": "ashby"}.get(host)
    if not kind or not parts or not re.fullmatch(r"[A-Za-z0-9_.\-]+", parts[0]) or parts[0] in (".", ".."):
        return None
    return kind, parts[0]


async def company_board(client, kind: str, slug: str) -> list[Posting]:
    name = slug.replace("-", " ").title()
    if kind == "greenhouse":
        data = await _get_json(client, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", {"content": "true"})
        return [Posting(f"{name} careers", j.get("title", ""), j.get("company_name") or name, j.get("absolute_url", ""),
                        (j.get("location") or {}).get("name", ""), plain(j.get("content")),
                        posted=(j.get("updated_at") or "")[:10]) for j in data.get("jobs", [])]
    if kind == "lever":
        data = await _get_json(client, f"https://api.lever.co/v0/postings/{slug}", {"mode": "json"})
        return [Posting(f"{name} careers", j.get("text", ""), name, j.get("hostedUrl", ""),
                        (j.get("categories") or {}).get("location", ""),
                        "\n".join([j.get("descriptionPlain") or "", *(plain(x.get("content")) for x in j.get("lists") or [])]),
                        j.get("workplaceType") == "remote") for j in data]
    data = await _get_json(client, f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    return [Posting(f"{name} careers", j.get("title", ""), name, j.get("jobUrl", ""), j.get("location", ""),
                    j.get("descriptionPlain") or plain(j.get("descriptionHtml")), bool(j.get("isRemote")),
                    (j.get("publishedAt") or "")[:10]) for j in data.get("jobs", []) if j.get("isListed", True)]


def active_sources() -> list:
    sources = [remotive, arbeitnow, jobicy, remoteok]
    if settings.adzuna_app_id and settings.adzuna_app_key:
        sources.append(adzuna)
    if settings.serpapi_key:
        sources.append(google_jobs)
    return sources


async def search(c: Candidate, prefs: dict, *, include_elsewhere: bool = False, min_score: int = 35,
                 limit: int = 60, client: httpx.AsyncClient | None = None) -> dict:
    """Query every source, score the results and return the best ones."""
    own = client is None
    client = client or httpx.AsyncClient(timeout=25, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    try:
        tasks = {f.__name__.replace("_", " ").title(): f(client, c, prefs) for f in active_sources()}
        for url in prefs.get("companies") or []:
            if board := parse_board(url):
                tasks[f"{board[1]} careers"] = company_board(client, *board)
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
    finally:
        if own:
            await client.aclose()

    postings, sources = [], []
    for name, res in zip(tasks, results):
        if isinstance(res, BaseException):
            # Don't log the exception text: request URLs can carry API keys.
            log.warning("job source %s failed: %s", name, type(res).__name__)
            sources.append({"name": name, "ok": False, "count": 0})
        else:
            sources.append({"name": name, "ok": True, "count": len(res)})
            postings += res
    found = await asyncio.to_thread(rank, c, postings, include_elsewhere, min_score, limit)
    return {"results": found, "sources": sources, "scanned": len(postings)}


def rank(c: Candidate, postings: list[Posting], include_elsewhere: bool, min_score: int, limit: int) -> list:
    best: dict[tuple[str, str, str], tuple] = {}
    for p in postings:
        url = safe_url(p.url)
        if not (url and "\x00" not in url and (p.title or "").strip() and (p.company or "").strip()):
            continue
        p.url = url
        for name in ("title", "company", "location", "description", "posted", "salary"):
            setattr(p, name, str(getattr(p, name) or "").replace("\x00", ""))
        m = score_job(c, title=p.title, description=p.description, location=p.location, remote=p.remote, tags=p.tags)
        if m.score < min_score or (not m.location_ok and not include_elsewhere):
            continue
        key = (p.company.strip().lower(), p.title.strip().lower(), p.location.strip().lower())
        if key not in best or m.score > best[key][1].score:
            best[key] = (p, m)
    return sorted(best.values(), key=lambda x: (x[1].score, x[0].posted), reverse=True)[:limit]


# ----------------------------------------------------------- search links
def search_links(c: Candidate, custom: list[dict] | None = None) -> list[dict]:
    """Ready-made searches the user opens themselves, one set per job title."""
    out = []
    place = c.location or ""
    for q in (c.titles[:3] or c.skills[:1]):
        qp, lp = quote_plus(q), quote_plus(place)
        slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
        links = [
            ("LinkedIn", f"https://www.linkedin.com/jobs/search/?keywords={qp}&location={lp}"),
            ("Naukri", f"https://www.naukri.com/{slug}-jobs?k={qp}&l={lp}"),
            ("Indeed", f"https://in.indeed.com/jobs?q={qp}&l={lp}"),
            ("Foundit", f"https://www.foundit.in/srp/results?query={qp}&locations={lp}"),
            ("Glassdoor", f"https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword={qp}"),
            ("Internshala", f"https://internshala.com/jobs/keywords-{quote(q)}/"),
            ("Google Jobs", f"https://www.google.com/search?q={quote_plus(f'{q} jobs {place}'.strip())}&udm=8"),
        ]
        for item in custom or []:
            url = item.get("url", "").replace("{query}", qp).replace("{location}", lp)
            if safe_url(url):
                links.append((item.get("name") or urlsplit(url).netloc, url))
        out.append({"query": q, "links": [{"name": n, "url": u} for n, u in links]})
    return out
