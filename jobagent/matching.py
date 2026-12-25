"""Score how well a job fits a resume (0-100), with the reasons shown to the user."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .taxonomy import CITY_SYNONYMS, INDIAN_PLACES, extract_skills

_SENIORITY = {"senior", "sr", "junior", "jr", "lead", "principal", "staff", "intern", "trainee", "graduate", "head",
              "chief", "ii", "iii", "i", "the", "of", "and", "a", "for", "remote", "m", "f", "d", "w", "x"}
_SENIOR_RX = re.compile(r"\b(senior|sr\.?|lead|principal|staff|head|director|architect|manager)\b", re.I)
_OPEN_REGIONS = re.compile(r"\b(worldwide|anywhere|global|apac|asia)\b", re.I)


@dataclass
class Candidate:
    titles: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    years: float | None = None
    location: str | None = None

    @classmethod
    def from_profile(cls, profile: dict, prefs: dict | None = None) -> "Candidate":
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
                   years=years, location=(prefs.get("location") or profile.get("location") or "").strip() or None)


@dataclass
class Match:
    score: int
    matched: list[str]
    missing: list[str]
    location_ok: bool
    note: str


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


def score_job(c: Candidate, *, title: str, description: str, location: str, remote: bool,
              tags: list[str] | None = None) -> Match:
    text = f"{title}\n{' , '.join(tags or [])}\n{description}"
    wanted_skills = extract_skills(text)
    mine = {s.lower() for s in c.skills}
    mine |= {k.lower() for s in c.skills for k in extract_skills(s)}
    matched = [s for s in wanted_skills if s.lower() in mine]
    # Skills the user listed that the taxonomy doesn't know.
    seen = {m.lower() for m in matched}
    low = text.lower()
    matched += [s for s in c.skills if s.lower() not in seen and not extract_skills(s) and len(s) > 2
                and re.search(rf"(?<![a-z0-9]){re.escape(s.lower())}(?![a-z0-9])", low)]
    missing = [s for s in wanted_skills if s.lower() not in mine]

    coverage = len(matched) / (len(matched) + len(missing)) if matched else 0.0
    skill = 0.5 * coverage + 0.5 * min(1.0, len(matched) / 5)
    title_fit = title_similarity(c.titles, title)
    loc_fit, loc_ok = location_fit(c.location, location, remote)

    exp_fit, note = 1.0, ""
    need = re.search(r"\b(\d{1,2})\s*(?:\+|-\s*\d{1,2})?\s*(?:years?|yrs?)\b[^.\n]{0,40}experience", low)
    if c.years is not None:
        if need and int(need.group(1)) > c.years + 1:
            exp_fit, note = 0.0, f"Asks for {need.group(1)}+ years; your resume shows {c.years:g}"
        elif c.years < 3 and _SENIOR_RX.search(title):
            exp_fit, note = 0.2, "Senior-level title"

    score = 45 * skill + 35 * title_fit + 12 * loc_fit + 8 * exp_fit
    if title_fit == 0 and len(matched) < 3:
        score *= 0.4  # nothing in common beyond a stray keyword
    elif exp_fit == 0:
        score *= 0.85
    if not loc_ok:
        score *= 0.75
    return Match(round(score), matched[:15], missing[:10], loc_ok, note)
