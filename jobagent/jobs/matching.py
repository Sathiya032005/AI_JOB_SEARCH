"""Score how well a job fits a resume (0-100), with the reasons shown to the user.

Seven parts, each 0..1, are combined with configurable weights. A part the posting says nothing
about (salary, education...) is left out instead of being guessed, and the rest are re-weighted."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from .taxonomy import CITY_SYNONYMS, INDIAN_PLACES, extract_skills

WEIGHTS = {"skills": 25, "responsibilities": 25, "experience": 15, "education": 10, "semantic": 10,
           "location": 10, "salary": 5}

_SENIORITY = {"senior", "sr", "junior", "jr", "lead", "principal", "staff", "intern", "trainee", "graduate", "head",
              "chief", "ii", "iii", "i", "the", "of", "and", "a", "for", "remote", "m", "f", "d", "w", "x"}
_SENIOR_RX = re.compile(r"\b(senior|sr\.?|lead|principal|staff|head|director|architect|manager)\b", re.I)
_OPEN_REGIONS = re.compile(r"\b(worldwide|anywhere|global|apac|asia)\b", re.I)
_NEED_YEARS = re.compile(r"\b(\d{1,2})\s*(?:\+|-\s*\d{1,2})?\s*(?:years?|yrs?)\b[^.\n]{0,40}experience", re.I)
_OPTIONAL = re.compile(r"nice[\s-]to[\s-]have|good[\s-]to[\s-]have|preferred|bonus|\ba plus\b|desirable|optional|advantage", re.I)
_REQUIRED = re.compile(r"requirement|required|must[\s-]have|qualification|what you(?:'ll)? (?:need|bring)|responsibilit|essential|mandatory", re.I)
# highest first; the level a posting asks for is the lowest one it accepts
_DEGREES = ((4, r"\bph\.?\s?d\b|\bdoctorate\b"),
            (3, r"\bmaster'?s\b|\bm\.?\s?tech\b|\bmba\b|\bmca\b|\bm\.sc?\b|\bm\.?e\.(?=\s|,|$)"),
            (2, r"\bbachelor'?s?\b|\bb\.?\s?tech\b|\bbca\b|\bb\.sc?\b|\bb\.?com\b|\bb\.e\b|\bundergraduate degree\b|\bdegree in\b"),
            (1, r"\bdiploma\b"))
_LEVEL_NAMES = {1: "diploma", 2: "bachelor's degree", 3: "master's degree", 4: "PhD"}
_STOP = set("a an and are as at be by for from has have in into is it its of on or our that the their this to we will "
            "with you your who what can all more than about job role work working team company experience years".split())


@dataclass
class Candidate:
    titles: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    years: float | None = None
    location: str | None = None
    education: str = ""
    background: str = ""             # experience and projects, as written in the resume
    min_salary: int | None = None    # per year
    salary_currency: str = "INR"
    work_mode: str = ""              # remote | hybrid | onsite | "" for any
    weights: dict = field(default_factory=dict)

    @classmethod
    def from_profile(cls, profile: dict, prefs: dict | None = None, weights: dict | None = None) -> "Candidate":
        prefs = prefs or {}
        skills = profile.get("skills") or []
        titles = prefs.get("titles") or profile.get("job_titles") or []
        if isinstance(skills, str):
            skills = skills.split(",")
        if isinstance(titles, str):
            titles = titles.split(",")
        try:
            years = float(profile["years_experience"])
        except (KeyError, TypeError, ValueError):
            years = None
        return cls(titles=[t.strip() for t in titles if t.strip()], skills=[s.strip() for s in skills if s.strip()],
                   years=years, location=(prefs.get("location") or profile.get("location") or "").strip() or None,
                   education=str(profile.get("education_summary") or profile.get("education") or ""),
                   background=f"{profile.get('experience') or ''}\n{profile.get('projects') or ''}".strip(),
                   min_salary=prefs.get("min_salary") or None, salary_currency=prefs.get("salary_currency") or "INR",
                   work_mode=prefs.get("work_mode") or "", weights=weights or {})

    def text(self) -> str:
        return f"{', '.join(self.titles)}\n{', '.join(self.skills)}\n{self.background}"


@dataclass
class Match:
    score: int
    matched: list[str]
    missing: list[str]
    location_ok: bool
    note: str
    details: dict = field(default_factory=dict)


def category(score: int) -> str:
    return "Excellent match" if score >= 80 else "Strong match" if score >= 65 else \
        "Moderate match" if score >= 45 else "Low match"


def clean_weights(raw: dict | None) -> dict:
    """The user's weights over the defaults. Unknown names and impossible numbers are refused."""
    out = dict(WEIGHTS)
    for k, v in (raw or {}).items():
        if k not in WEIGHTS or isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100:
            raise ValueError(f"Weight '{k}' must be one of {', '.join(WEIGHTS)} and between 0 and 100")
        out[k] = v
    if not sum(out.values()):
        raise ValueError("At least one weight must be above 0")
    return out


def _words(title: str) -> set[str]:
    title = re.sub(r"full[\s\-]?stack", "fullstack", title.lower())
    title = re.sub(r"(front|back)[\s\-]?end", r"\1end", title)
    return {w.rstrip("s") if len(w) > 3 else w for w in re.findall(r"[a-z0-9+#.]+", title)} - _SENIORITY


def title_similarity(wanted: list[str], job_title: str) -> float:
    have = _words(job_title)
    return max((len(w & have) / len(w) for w in map(_words, wanted) if w), default=0.0)


def location_fit(where: str | None, job_location: str, remote: bool) -> tuple[float, bool]:
    """Return (fit 0..1, can this person realistically apply from where they are)."""
    loc = (job_location or "").lower()
    remote = remote or "remote" in loc
    if not where:
        return (0.7 if remote else 0.5), True
    mine = where.lower()
    names = next((g for g in CITY_SYNONYMS if mine in g), {mine})
    if any(re.search(rf"\b{re.escape(n)}\b", loc) for n in names):
        return 1.0, True
    in_india = mine in INDIAN_PLACES
    if in_india and re.search(r"\bindia\b", loc):
        return (0.9 if remote or mine == "india" else 0.6), True
    if remote and _OPEN_REGIONS.search(loc):
        return 0.9, True
    if remote and not re.sub(r"\b(flexible|remote|work|from|home|anywhere|fully|only)\b|[\W_]+", "", loc):
        return 0.6, True
    if not loc.strip():
        return 0.3, True
    return 0.0, False  # another city or country, or remote limited to one


def split_requirements(text: str) -> tuple[list[str], list[str]]:
    """(mandatory, optional) skills. A skill is optional only when every mention of it is on a
    'nice to have' line or under such a heading."""
    optional_lines, other, in_optional = [], [], False
    for line in re.split(r"\n|(?<=[.;])\s+", text):
        heading = len(line.strip()) < 60 and not line.strip().endswith((".", ";"))
        if _OPTIONAL.search(line):
            optional_lines.append(line)
            in_optional = heading and len(extract_skills(line)) == 0
        elif heading and _REQUIRED.search(line):
            in_optional = False
            other.append(line)
        else:
            (optional_lines if in_optional else other).append(line)
    required = extract_skills("\n".join(other))
    low = {r.lower() for r in required}
    return required, [s for s in extract_skills("\n".join(optional_lines)) if s.lower() not in low]


def tokens(text: str) -> list[str]:
    return [w.rstrip(".") for w in re.findall(r"[a-z0-9][a-z0-9+#.]*", (text or "").lower())
            if len(w) > 1 and w not in _STOP]


def lexical_similarity(a: str, b: str) -> float:
    """Cosine over damped word counts: works with no AI model installed."""
    x, y = Counter(tokens(a)), Counter(tokens(b))
    if not x or not y:
        return 0.0
    f = lambda n: 1 + math.log(n)
    dot = sum(f(x[w]) * f(y[w]) for w in x.keys() & y.keys())
    return dot / math.sqrt(sum(f(n) ** 2 for n in x.values()) * sum(f(n) ** 2 for n in y.values()))


def degree_level(text: str, lowest: bool = False) -> int | None:
    found = [lvl for lvl, rx in _DEGREES if re.search(rx, text or "", re.I)]
    return (min(found) if lowest else max(found)) if found else None


def required_years(description: str) -> int | None:
    m = _NEED_YEARS.search(description or "")
    return int(m.group(1)) if m else None


def combine(parts: dict, weights: dict, factor: float) -> int:
    known = {k: v for k, v in parts.items() if v is not None and weights.get(k)}
    total = sum(weights[k] for k in known)
    return max(0, min(100, round(100 * factor * sum(weights[k] * v for k, v in known.items()) / total))) if total else 0


def score_job(c: Candidate, *, title: str, description: str, location: str, remote: bool,
              tags: list[str] | None = None, work_mode: str = "", salary: dict | None = None) -> Match:
    text = f"{title}\n{' , '.join(tags or [])}\n{description}"
    required, optional = split_requirements(text)
    mine = {s.lower() for s in c.skills}
    mine |= {k.lower() for s in c.skills for k in extract_skills(s)}
    have_req = [s for s in required if s.lower() in mine]
    have_opt = [s for s in optional if s.lower() in mine]
    # Skills the user listed that the taxonomy doesn't know.
    seen = {m.lower() for m in have_req + have_opt}
    low = text.lower()
    extra = [s for s in c.skills if s.lower() not in seen and not extract_skills(s) and len(s) > 2
             and re.search(rf"(?<![a-z0-9]){re.escape(s.lower())}(?![a-z0-9])", low)]
    matched = have_req + extra + have_opt
    miss_req = [s for s in required if s.lower() not in mine]
    miss_opt = [s for s in optional if s.lower() not in mine]

    got = len(have_req) + len(extra) + 0.3 * len(have_opt)
    want = got + len(miss_req) + 0.3 * len(miss_opt)  # one absent optional skill barely counts
    parts: dict[str, float | None] = dict.fromkeys(WEIGHTS)
    parts["skills"] = 0.5 * got / want + 0.5 * min(1.0, len(matched) / 5) if matched else 0.0
    title_fit = title_similarity(c.titles, title)
    if c.background and len(description) > 200:
        overlap = min(1.0, lexical_similarity(c.background, description) * 3)
        parts["responsibilities"] = 0.7 * title_fit + 0.3 * overlap
    else:
        parts["responsibilities"] = title_fit
    parts["semantic"] = min(1.0, lexical_similarity(c.text(), text) * 3)

    loc_fit, loc_ok = location_fit(c.location, location, remote)
    if c.work_mode and work_mode and c.work_mode != work_mode:
        loc_fit *= 0.5
    parts["location"] = loc_fit

    note, need = "", required_years(description)
    if c.years is not None:
        if need is not None:
            gap = need - c.years
            parts["experience"] = 1.0 if gap <= 0 else 0.7 if gap <= 1 else 0.0
            if gap > 1:
                note = f"Asks for {need}+ years; your resume shows {c.years:g}"
        elif c.years < 3 and _SENIOR_RX.search(title):
            parts["experience"], note = 0.2, "Senior-level title"
    asked = degree_level(description, lowest=True)
    have = degree_level(c.education)
    if asked and have:
        parts["education"] = 1.0 if have >= asked else 0.4
    pay_ok = None
    if c.min_salary and salary and salary.get("max") and salary.get("currency") == c.salary_currency:
        pay_ok = salary["max"] >= c.min_salary
        parts["salary"] = 1.0 if pay_ok else max(0.0, 1 - 2 * (1 - salary["max"] / c.min_salary))

    factor = 1.0
    if title_fit == 0 and len(matched) < 3:
        factor *= 0.4  # nothing in common beyond a stray keyword
    elif parts["experience"] == 0:
        factor *= 0.85
    if not loc_ok:
        factor *= 0.75
    weights = clean_weights(c.weights)
    score = combine(parts, weights, factor)

    reasons = []
    if title_fit >= 0.5:
        reasons.append("The title fits the roles you are looking for")
    if matched:
        reasons.append(f"You have {len(have_req) + len(extra)} of the {len(have_req) + len(extra) + len(miss_req)} main skills it mentions")
    if parts["experience"] == 1.0:
        reasons.append(f"Your {c.years:g} years meet the {need}+ it asks for")
    if parts["education"] == 1.0:
        reasons.append(f"Your education meets the {_LEVEL_NAMES[asked]} it asks for")
    if pay_ok:
        reasons.append("The pay reaches your minimum")
    if loc_fit >= 0.9:
        reasons.append("The location works for you")
    details = {
        "category": category(score), "parts": {k: None if v is None else round(v, 3) for k, v in parts.items()},
        "weights": weights, "factor": round(factor, 4), "reasons": reasons,
        "missing_required": miss_req[:10], "missing_optional": miss_opt[:10],
        "experience": {"required": need, "yours": c.years},
        "education": {"required": _LEVEL_NAMES.get(asked), "ok": None if parts["education"] is None else parts["education"] == 1.0},
        "salary_ok": pay_ok, "limited_info": len(description) < 200,
    }
    return Match(score, matched[:15], (miss_req + miss_opt)[:10], loc_ok, note, details)


def apply_semantic(m: Match, similarity: float) -> None:
    """Swap the word-overlap part for an embedding similarity (already scaled to 0..1)."""
    d = m.details
    d["parts"]["semantic"] = round(max(0.0, min(1.0, similarity)), 3)
    d["semantic_model"] = True
    m.score = combine(d["parts"], d["weights"], d["factor"])
    d["category"] = category(m.score)
