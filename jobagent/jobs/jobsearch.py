"""Find jobs through public job APIs, and build search links for the job boards.

Only published APIs are called. LinkedIn, Naukri, Indeed and the other boards forbid
automated access, so for those the user gets a ready-made search link to open."""
from __future__ import annotations

import asyncio
import dataclasses
import html
import logging
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote, quote_plus, urlsplit, urlunsplit

import httpx

from ..config import settings
from .matching import Candidate, required_years, score_job

log = logging.getLogger("jobagent.search")

USER_AGENT = "JobPilot/1.0 (personal job search)"
CACHE_SECONDS = 3600  # the free APIs ask callers not to poll them often
_cache: dict[str, tuple[float, object]] = {}
SOURCE_TIMEOUT = 30      # seconds one source may take in total, retries included
REQUEST_TIMEOUT = 15     # seconds for a single HTTP request
RETRIES = 2              # extra attempts after a timeout, a network error, 429 or 5xx
RETRY_DELAY = 0.4        # seconds, doubled on every retry
MAX_CACHE = 200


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
    job_type: str = ""           # full_time | part_time | contract | internship | freelance | ""
    salary_min: int | None = None  # yearly equivalent, whole units of salary_currency
    salary_max: int | None = None
    salary_currency: str = ""
    work_mode: str = ""          # remote | hybrid | onsite | ""
    level: str = ""              # internship | fresher | mid | senior | ""
    visa: str = ""               # yes | no | "" when the posting does not say

    def extras(self) -> dict:
        """Normalised fields stored next to the posting."""
        return {"remote": self.remote, "job_type": self.job_type, "salary_min": self.salary_min,
                "salary_max": self.salary_max, "salary_currency": self.salary_currency, "tags": self.tags[:15],
                "work_mode": self.work_mode, "level": self.level, "visa": self.visa}


# ------------------------------------------------------------ normalisation
_CURRENCIES = {"$": "USD", "usd": "USD", "us$": "USD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP",
               "₹": "INR", "inr": "INR", "rs": "INR", "rs.": "INR", "cad": "CAD", "aud": "AUD", "chf": "CHF",
               "sgd": "SGD", "aed": "AED"}
_NUM = r"(\d[\d,]*(?:\.\d+)?)\s*(k|m|lpa|l|lakhs?|lacs?)?"
_SALARY_RX = re.compile(rf"{_NUM}(?:\s*(?:-|–|—|to)\s*(?:[^\d\s]{{0,3}}\s*){_NUM})?", re.I)
_JOB_TYPES = (("internship", r"\b(intern|internship|trainee|apprentice)\b"),
              ("freelance", r"\b(freelance|freelancer)\b"),
              ("contract", r"\b(contract|contractor|temporary|temp|fixed[\s-]?term)\b"),
              ("part_time", r"\bpart[\s_-]?time\b"),
              ("full_time", r"\bfull[\s_-]?time|permanent\b"))


def detect_currency(text: str) -> str:
    low = text.lower()
    for sym in ("us$", "₹", "€", "£", "$"):
        if sym in low:
            return _CURRENCIES[sym]
    m = re.search(r"\b(usd|eur|gbp|inr|cad|aud|chf|sgd|aed|rs\.?)(?![a-z])", low)
    return _CURRENCIES[m.group(1)] if m else ""


def normalize_salary(text: str | None) -> dict:
    """'$80k - $100k', '₹10-15 LPA', '£50/hour' -> yearly min/max and currency (empty when unknown)."""
    text = str(text or "")
    empty = {"min": None, "max": None, "currency": ""}
    m = _SALARY_RX.search(text.replace("\u00a0", " "))
    if not m:
        return empty

    def value(num, unit):
        try:
            n = float(num.replace(",", ""))
        except ValueError:
            return None
        unit = (unit or "").lower()
        return n * (1e3 if unit == "k" else 1e6 if unit == "m" else 1e5 if unit.startswith(("l", "lpa")) else 1)

    lo, hi = value(m.group(1), m.group(2)), value(m.group(3), m.group(4)) if m.group(3) else None
    if lo is None:
        return empty
    if hi is not None and not m.group(2) and m.group(4):
        lo = value(m.group(1), m.group(4))  # '10-15 LPA': the unit belongs to both numbers
    low = text.lower()
    factor = 1
    if re.search(r"/\s*(hr|hour)|per hour|hourly|an hour", low):
        factor = 2080
    elif re.search(r"/\s*(mo|month)|per month|monthly", low):
        factor = 12
    elif re.search(r"/\s*(wk|week)|per week|weekly", low):
        factor = 52
    elif re.search(r"/\s*(day)|per day|daily", low):
        factor = 260
    lo, hi = lo * factor, (hi * factor if hi is not None else None)
    if hi is not None and hi < lo:
        lo, hi = hi, lo
    currency = detect_currency(text) or ("INR" if re.search(r"\blpa\b|lakh|lac", low) else "")
    # Anything under a plausible yearly pay (a stray number such as "3 years") is not a salary.
    if (hi or lo) < (1000 if factor == 1 else 1):
        return empty
    if not currency and factor == 1 and not (m.group(2) or m.group(4)) and (hi or lo) < 10000:
        return empty  # a bare number such as "2020 candidates"
    return {"min": int(round(lo)), "max": int(round(hi if hi is not None else lo)), "currency": currency}


def detect_job_type(*texts: str) -> str:
    blob = " ".join(t for t in texts if t).lower()
    for kind, rx in _JOB_TYPES:
        if re.search(rx, blob):
            return kind
    return ""


def detect_remote(remote: bool, location: str, title: str = "", tags: list[str] | None = None) -> bool:
    blob = f"{location} {title} {' '.join(tags or [])}".lower()
    if re.search(r"\bon[\s-]?site\b|\bhybrid\b", location.lower()) and not remote:
        return False
    return bool(remote or re.search(r"\bremote\b|\bwork from home\b|\bwfh\b|\banywhere\b", blob))


def detect_work_mode(remote: bool, location: str, description: str = "") -> str:
    if re.search(r"\bhybrid\b", f"{location} {description[:1500]}", re.I):
        return "hybrid"
    if remote:
        return "remote"
    return "onsite" if (location or "").strip() else ""


def detect_level(title: str, description: str = "") -> str:
    """Experience level from the title first, then from the years the posting asks for."""
    if re.search(r"\b(intern|internship|apprentice)\b", title, re.I):
        return "internship"
    if re.search(r"\b(senior|sr\.?|lead|principal|staff|head|director|manager|architect)\b", title, re.I):
        return "senior"
    years = required_years(description)
    if re.search(r"\b(fresher|graduate|trainee|entry[\s-]level|junior|jr\.?)\b", title, re.I) or years == 0 \
            or re.search(r"\b(freshers?|recent graduates?|entry[\s-]level|no (?:prior )?experience (?:is )?(?:required|needed))\b",
                         description, re.I):
        return "fresher"
    if years is None:
        return ""
    return "fresher" if years <= 1 else "mid" if years < 5 else "senior"


def detect_visa(description: str) -> str:
    if re.search(r"(?:no|not|unable to|cannot|can't|don't|without)\b[^.\n]{0,40}(?:visa|sponsor)", description, re.I):
        return "no"
    if re.search(r"visa sponsorship|sponsor (?:your |a )?visa|relocation and visa", description, re.I):
        return "yes"
    return ""


def parse_date(value) -> str:
    """Any of ISO text, RFC 2822 text, or epoch seconds/milliseconds -> 'YYYY-MM-DD' ('' when unknown)."""
    if value in (None, "", 0):
        return ""
    try:
        if isinstance(value, (int, float)) or str(value).strip().isdigit():
            n = float(value)
            n = n / 1000 if n > 1e11 else n
            return datetime.fromtimestamp(n, timezone.utc).strftime("%Y-%m-%d")
        text = str(value).strip()
        if re.match(r"\d{4}-\d{2}-\d{2}", text):
            return text[:10]
        return parsedate_to_datetime(text).strftime("%Y-%m-%d")
    except (ValueError, TypeError, OverflowError, OSError):
        return ""


def plain(text: str | None) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"(?i)<(br|/p|/li|/h\d)[^>]*>", "\n", text)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def safe_url(url: str | None) -> str | None:
    """Links come from third parties and are shown to the user: allow web addresses only."""
    url = (url or "").strip()
    p = urlsplit(url)
    return url if p.scheme in ("http", "https") and p.netloc else None


async def _fetch(client: httpx.AsyncClient, url: str, params: dict | None = None, *, kind: str = "json"):
    """GET with a short cache and a few retries for flaky servers. kind: 'json' or 'text'."""
    key = f"{kind}:{url}?{sorted((params or {}).items())}"
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    for attempt in range(RETRIES + 1):
        try:
            r = await client.get(url, params=params, timeout=REQUEST_TIMEOUT)
            if r.status_code == 429 or r.status_code >= 500:
                raise httpx.HTTPStatusError("retryable", request=r.request, response=r)
            r.raise_for_status()
            data = r.json() if kind == "json" else r.text
            break
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            retryable = isinstance(e, httpx.TransportError) or e.response.status_code == 429 \
                or e.response.status_code >= 500
            if not retryable or attempt == RETRIES:
                raise
            await asyncio.sleep(RETRY_DELAY * 2 ** attempt)
    if len(_cache) >= MAX_CACHE:
        for k in sorted(_cache, key=lambda k: _cache[k][0])[:MAX_CACHE // 4]:
            _cache.pop(k, None)
    _cache[key] = (time.time(), data)
    return data


async def _get_json(client: httpx.AsyncClient, url: str, params: dict | None = None):
    return await _fetch(client, url, params)


def _items(data, key: str) -> list[dict]:
    """The list of job dicts under data[key], whatever the server sent."""
    rows = data.get(key) if isinstance(data, dict) else data
    return [j for j in rows if isinstance(j, dict)] if isinstance(rows, list) else []


def _s(value) -> str:
    return value if isinstance(value, str) else ("" if value is None else str(value))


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


async def himalayas(client, c: Candidate, prefs) -> list[Posting]:
    data = await _get_json(client, "https://himalayas.app/jobs/api", {"limit": 100})
    out = []
    for j in _items(data, "jobs"):
        lo, hi = j.get("minSalary"), j.get("maxSalary")
        salary = f"{lo}-{hi} {_s(j.get('currency'))}".strip() if lo else ""
        where = ", ".join(_s(x) for x in j.get("locationRestrictions") or []) or "Worldwide"
        out.append(Posting("Himalayas", _s(j.get("title")), _s(j.get("companyName")),
                           _s(j.get("applicationLink") or j.get("guid")), where, plain(_s(j.get("description"))
                                                                                       or _s(j.get("excerpt"))),
                           True, parse_date(j.get("pubDate")), salary,
                           [_s(x) for x in j.get("categories") or []],
                           job_type=detect_job_type(_s(j.get("employmentType")))))
    return out


async def the_muse(client, c: Candidate, prefs) -> list[Posting]:
    out = []
    for q in (c.titles[:1] or c.skills[:1]) or [""]:
        params = {"page": 1, "descending": "true"}
        if q:
            params["category"] = q
        data = await _get_json(client, "https://www.themuse.com/api/public/jobs", params)
        for j in _items(data, "results"):
            locs = ", ".join(_s(x.get("name")) for x in j.get("locations") or [] if isinstance(x, dict))
            levels = " ".join(_s(x.get("name")) for x in j.get("levels") or [] if isinstance(x, dict))
            out.append(Posting("The Muse", _s(j.get("name")), _s((j.get("company") or {}).get("name")),
                               _s((j.get("refs") or {}).get("landing_page")), locs, plain(_s(j.get("contents"))),
                               "flexible" in locs.lower() or "remote" in locs.lower(),
                               parse_date(j.get("publication_date")),
                               tags=[_s(x.get("name")) for x in j.get("categories") or [] if isinstance(x, dict)],
                               job_type=detect_job_type(levels)))
    return out


def parse_rss(text: str) -> list[dict]:
    """Tiny, defensive RSS reader. Feeds are third-party input, so DTDs and entities are refused."""
    if not text or re.search(r"<!(DOCTYPE|ENTITY)", text, re.I):
        return []
    try:
        root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    except ET.ParseError:
        return []
    rows = []
    for item in root.iter("item"):
        row = {}
        for child in item:
            tag = child.tag.rsplit("}", 1)[-1]
            row.setdefault(tag, (child.text or "").strip())
        rows.append(row)
    return rows


async def weworkremotely(client, c: Candidate, prefs) -> list[Posting]:
    feed = await _fetch(client, "https://weworkremotely.com/remote-jobs.rss", kind="text")
    out = []
    for row in parse_rss(feed):
        company, sep, title = row.get("title", "").partition(":")
        if not sep:
            company, title = row.get("company", ""), row.get("title", "")
        out.append(Posting("We Work Remotely", title.strip(), company.strip(), row.get("link") or row.get("guid", ""),
                           row.get("region") or "Worldwide", plain(row.get("description")), True,
                           parse_date(row.get("pubDate")), tags=[t for t in [row.get("category")] if t],
                           job_type=detect_job_type(row.get("type", ""))))
    return out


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
            "jobs.lever.co": "lever", "jobs.ashbyhq.com": "ashby",
            "careers.smartrecruiters.com": "smartrecruiters", "jobs.smartrecruiters.com": "smartrecruiters"}.get(host)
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
    if kind == "smartrecruiters":  # the list has no description, so these match on title and location
        data = await _get_json(client, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings", {"limit": 100})
        out = []
        for j in _items(data, "content"):
            loc = j.get("location") if isinstance(j.get("location"), dict) else {}
            dept = j.get("department") if isinstance(j.get("department"), dict) else {}
            out.append(Posting(f"{name} careers", _s(j.get("name")), _s((j.get("company") or {}).get("name")) or name,
                               f"https://jobs.smartrecruiters.com/{slug}/{_s(j.get('id'))}",
                               ", ".join(_s(loc.get(k)) for k in ("city", "region", "country") if loc.get(k)),
                               remote=bool(loc.get("remote")), posted=parse_date(j.get("releasedDate")),
                               tags=[_s(dept.get("label"))] if dept.get("label") else []))
        return out
    data = await _get_json(client, f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    return [Posting(f"{name} careers", j.get("title", ""), name, j.get("jobUrl", ""), j.get("location", ""),
                    j.get("descriptionPlain") or plain(j.get("descriptionHtml")), bool(j.get("isRemote")),
                    (j.get("publishedAt") or "")[:10]) for j in data.get("jobs", []) if j.get("isListed", True)]


def active_sources() -> list:
    sources = [remotive, arbeitnow, jobicy, remoteok, himalayas, the_muse, weworkremotely]
    if settings.adzuna_app_id and settings.adzuna_app_key:
        sources.append(adzuna)
    if settings.serpapi_key:
        sources.append(google_jobs)
    return sources


async def _run_source(name: str, coro) -> dict:
    """Run one source with its own deadline; any failure stays inside this source."""
    start = time.monotonic()
    try:
        res = await asyncio.wait_for(coro, SOURCE_TIMEOUT)
        res = [p for p in res if isinstance(p, Posting)]
        return {"name": name, "ok": True, "count": len(res), "postings": res,
                "ms": int((time.monotonic() - start) * 1000)}
    except asyncio.CancelledError:
        raise
    except BaseException as e:  # noqa: BLE001 - isolation is the point
        # Don't log the exception text: request URLs can carry API keys.
        log.warning("job source %s failed: %s", name, type(e).__name__)
        reason = "timeout" if isinstance(e, (asyncio.TimeoutError, httpx.TimeoutException)) else type(e).__name__
        return {"name": name, "ok": False, "count": 0, "postings": [], "error": reason,
                "ms": int((time.monotonic() - start) * 1000)}


def _query_terms(query: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9+#]+", (query or "").lower()) if len(t) > 1]


def _matches_query(p: Posting, terms: list[str]) -> bool:
    """Every word of the user's keyword search must appear in the posting (prefix match, so 'robot' finds 'robotics')."""
    hay = " ".join([p.title or "", p.company or "", p.description or "", " ".join(map(str, p.tags or []))]).lower()
    words = set(re.findall(r"[a-z0-9+#]+", hay))
    return all(any(w.startswith(t) for w in words) for t in terms)


async def search(c: Candidate, prefs: dict, *, include_elsewhere: bool = False, min_score: int = 35,
                 limit: int = 100, client: httpx.AsyncClient | None = None, query: str = "", employer_jobs: bool = False) -> dict:
    """Query every source, score the results and return the best ones.
    With a keyword `query` (e.g. 'robotics'), every source is searched for it and only postings that
    contain it are kept, still ranked by how well they fit the resume."""
    terms = _query_terms(query)
    if terms:
        c = dataclasses.replace(c, titles=[query.strip()])
        min_score = min(min_score, 15)
    own = client is None
    client = client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True,
                                         headers={"User-Agent": USER_AGENT})
    try:
        tasks = {f.__name__.replace("_", " ").title(): f(client, c, prefs) for f in active_sources()}
        for url in prefs.get("companies") or []:
            if board := parse_board(url):
                tasks[f"{board[1]} careers"] = company_board(client, *board)
        if employer_jobs:
            from . import employers  # it builds on this module
            if employers.enabled():
                tasks["Employer career pages"] = employers.source(c, terms)
        done = await asyncio.gather(*(_run_source(n, t) for n, t in tasks.items()))
    finally:
        if own:
            await client.aclose()

    postings = [p for d in done for p in d.pop("postings")]
    if terms:
        postings = [p for p in postings if _matches_query(p, terms)]
    found = await asyncio.to_thread(rank, c, postings, include_elsewhere, min_score, limit)
    return {"results": found, "sources": list(done), "scanned": len(postings)}


def _norm(text: str) -> str:
    text = re.sub(r"\((?:m|f|d|w|x|/|\s)+\)|\[.*?\]", " ", text.lower())  # '(m/f/d)', '[Remote]'
    text = re.sub(r"\b(inc|llc|ltd|gmbh|pvt|private|limited|corp|co)\b\.?", " ", text)
    return re.sub(r"[^a-z0-9+#]+", " ", text).strip()


def canonical_url(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", ""))


def _recency_bonus(posted: str) -> float:
    try:
        age = (datetime.now(timezone.utc).date() - datetime.strptime(posted[:10], "%Y-%m-%d").date()).days
    except ValueError:
        return 0.0
    return 3.0 if age <= 3 else 2.0 if age <= 14 else 1.0 if age <= 30 else 0.0


def rank(c: Candidate, postings: list[Posting], include_elsewhere: bool, min_score: int, limit: int) -> list:
    best: dict[tuple, tuple] = {}
    seen_urls: dict[str, tuple] = {}
    for p in postings:
        url = safe_url(p.url)
        if not (url and "\x00" not in url and (p.title or "").strip() and (p.company or "").strip()):
            continue
        p.url = url
        for name in ("title", "company", "location", "description", "posted", "salary"):
            setattr(p, name, str(getattr(p, name) or "").replace("\x00", ""))
        p.tags = [str(t) for t in (p.tags if isinstance(p.tags, list) else []) if isinstance(t, (str, int))]
        p.remote = detect_remote(p.remote, p.location, p.title, p.tags)
        p.job_type = p.job_type or detect_job_type(p.title, " ".join(p.tags))
        if p.salary_min is None:
            sal = normalize_salary(p.salary)
            p.salary_min, p.salary_max, p.salary_currency = sal["min"], sal["max"], sal["currency"]
        p.work_mode = detect_work_mode(p.remote, p.location, p.description)
        p.level = detect_level(p.title, p.description)
        p.visa = detect_visa(p.description)
        m = score_job(c, title=p.title, description=p.description, location=p.location, remote=p.remote, tags=p.tags,
                      work_mode=p.work_mode, salary={"max": p.salary_max, "currency": p.salary_currency})
        if m.score < min_score or (not m.location_ok and not include_elsewhere):
            continue
        loc = "remote" if p.remote else _norm(p.location)
        key = (_norm(p.company), _norm(p.title), loc)
        rank_value = m.score + _recency_bonus(p.posted) + (0.5 if p.salary_min else 0)
        for dup in (best.get(key), seen_urls.get(canonical_url(url))):
            if dup and dup[2] >= rank_value:
                break
        else:
            old = best.get(key) or seen_urls.get(canonical_url(url))
            if old:  # the better copy replaces the weaker one under every key
                for k in [k for k, v in best.items() if v is old]:
                    del best[k]
                for k in [k for k, v in seen_urls.items() if v is old]:
                    del seen_urls[k]
            entry = (p, m, rank_value)
            best[key] = entry
            seen_urls[canonical_url(url)] = entry
    ordered = sorted(best.values(), key=lambda x: (x[2], x[0].posted), reverse=True)[:limit]
    return [(p, m) for p, m, _ in ordered]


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
