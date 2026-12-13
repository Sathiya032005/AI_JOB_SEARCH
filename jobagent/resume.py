"""Read a resume (PDF or DOCX) and pull out the details needed to search and match jobs.

Everything here is a *suggestion*: the user checks and saves it before it is used to
fill any application. Nothing is invented; a field that is not found stays empty."""
from __future__ import annotations

import re
import zipfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

from .taxonomy import CITIES, extract_skills

MAX_BYTES = 5 * 1024 * 1024
_MAX_XML_BYTES = 20 * 1024 * 1024  # guards against zip bombs
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class ResumeError(ValueError):
    pass


# ----------------------------------------------------------------- text
def extract_text(path: str | Path) -> str:
    path = Path(path)
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            text = _pdf_text(path)
        elif ext == ".docx":
            text = _docx_text(path)
        elif ext == ".doc":
            raise ResumeError("Old .doc files can't be read. Save the resume as PDF or DOCX and upload it again.")
        else:
            raise ResumeError("Resume must be a PDF or DOCX file")
    except ResumeError:
        raise
    except Exception as e:  # corrupt or password-protected file
        raise ResumeError("Could not read this file. It may be damaged or password protected.") from e
    text = text.replace("\x00", "")
    if len(text.strip()) < 30:
        raise ResumeError("No text found in the resume. A scanned image can't be read; export a text PDF or DOCX.")
    return text


def _pdf_text(path: Path) -> str:
    from pypdf import PdfReader
    pages = PdfReader(str(path)).pages[:10]
    parts = [p.extract_text() or "" for p in pages]
    # Links are often hidden behind words like "LinkedIn", so read them from annotations too.
    for p in pages:
        for ref in p.get("/Annots") or []:
            uri = (ref.get_object().get("/A") or {}).get("/URI")
            if uri:
                parts.append(str(uri))
    return "\n".join(parts)


def _docx_text(path: Path) -> str:
    lines: list[str] = []
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist() if i.filename.endswith((".xml", ".rels"))) > _MAX_XML_BYTES:
            raise ResumeError("This document is too large to read")
        names = z.namelist()
        parts = sorted(n for n in names if re.fullmatch(r"word/header\d*\.xml", n)) + ["word/document.xml"]
        for name in parts:
            for para in ElementTree.fromstring(z.read(name)).iter(f"{_W}p"):
                bits = []
                for el in para.iter():
                    if el.tag == f"{_W}t":
                        bits.append(el.text or "")
                    elif el.tag == f"{_W}tab":
                        bits.append(" ")
                    elif el.tag in (f"{_W}br", f"{_W}cr"):
                        bits.append("\n")
                lines.append("".join(bits))
        for name in (n for n in names if n.endswith(".rels")):
            for rel in ElementTree.fromstring(z.read(name)):
                if rel.get("TargetMode") == "External":
                    lines.append(rel.get("Target", ""))
    return "\n".join(lines)


# ----------------------------------------------------------------- sections
_HEADINGS = {
    "summary": r"(professional |career )?(summary|profile|objective)|about me",
    "skills": r"(technical |key |core )?(skills?( (&|and) \w+)?|competencies|technologies)|skill set|tech stack",
    "experience": r"(work |professional |employment )?(experience|history)|employment|internships?",
    "education": r"education(al)?( (background|qualifications?))?|academics?|qualifications?",
    "projects": r"(academic |personal |key )?projects?",
    "certifications": r"certifications?|certificates|licen[cs]es|courses",
    "other": r"achievements|awards|languages|interests|hobbies|declaration|references|personal details",
}


def _heading(line: str) -> str | None:
    s = line.strip().strip(":•-–—|# ").lower()
    if not s or len(s) > 45:
        return None
    return next((k for k, rx in _HEADINGS.items() if re.fullmatch(rx, s)), None)


def split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        h = _heading(line)
        if h:
            current = h
            sections.setdefault(current, [])
            continue
        # "Skills: Python, SQL" on one line
        m = re.match(r"^(technical skills|key skills|skills)\s*[:\-–]\s*(.+)$", line, re.I)
        if m:
            sections.setdefault("skills", []).append(m.group(2))
            continue
        sections[current].append(line)
    return sections


# ----------------------------------------------------------------- fields
_TITLE_NOUNS = (r"engineer|developer|analyst|manager|designer|scientist|consultant|specialist|executive|associate|"
                r"administrator|architect|intern|tester|lead|coordinator|accountant|recruiter|writer|strategist|"
                r"marketer|officer|programmer|representative|technician|assistant|trainer|teacher|nurse")
_TITLE_MODIFIERS = (r"senior|sr\.?|junior|jr\.?|principal|staff|chief|associate|assistant|graduate|trainee|software|"
                    r"web|full[- ]?stack|front[- ]?end|back[- ]?end|data|business|product|project|program|qa|test|"
                    r"devops|cloud|machine learning|ml|ai|mobile|android|ios|ui/?ux|ui|ux|graphic|digital|marketing|"
                    r"social media|content|seo|ppc|amazon|e-?commerce|sales|account|hr|human resources|financial|"
                    r"finance|operations|supply chain|customer (?:support|success|service)|technical|support|system|"
                    r"systems|network|security|database|python|java|\.net|react|node(?:\.js)?|php|salesforce|sap|"
                    r"power bi|automation|research|quality|brand|performance|growth|solutions?|it")
_TITLE_RX = re.compile(rf"(?<![A-Za-z])((?:(?:{_TITLE_MODIFIERS})[ \-/]+){{0,3}}(?:{_TITLE_NOUNS}))(?![A-Za-z])", re.I)

_MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_DATE = r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\s,'’\-]*|(\d{1,2})\s*[/.]\s*)?((?:19|20)\d{2})"
_RANGE_RX = re.compile(rf"{_DATE}\s*(?:-|–|—|to|till)\s*(?:(present|current|now|till date|date)|{_DATE})", re.I)


def _find_email(text: str) -> str | None:
    m = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text)
    return m.group(0) if m else None


def _find_phone(lines: list[str]) -> str | None:
    for line in lines:
        for m in re.finditer(r"(?<![\w/])(\+?\d[\d\s().\-]{7,18}\d)(?![\w/])", line):
            raw = m.group(1).strip()
            digits = re.sub(r"\D", "", raw)
            if 10 <= len(digits) <= 15 and not re.search(r"(19|20)\d{2}\s*[-–]\s*(19|20)\d{2}", raw):
                return raw
    return None


def _find_url(text: str, rx: str) -> str | None:
    m = re.search(rf"(?:https?://)?(?:www\.)?{rx}", text, re.I)
    if not m:
        return None
    url = m.group(0).rstrip("/.,)")
    return url if url.lower().startswith("http") else "https://" + url


def _find_name(header: list[str]) -> str | None:
    for line in header[:6]:
        s = re.split(r"\s*[|•,]\s*|\s{3,}|\s+[-–—]\s+", line.strip())[0]
        s = re.sub(r"^name\s*:\s*", "", s, flags=re.I).strip()
        words = s.split()
        if (1 < len(words) <= 4 and all(re.fullmatch(r"[^\W\d_][^\W\d_.'\-]*\.?|[^\W\d_]\.", w) for w in words)
                and not _TITLE_RX.search(s) and not re.search(r"resume|curriculum|vitae", s, re.I)):
            return s.title() if s.isupper() or s.islower() else s
    return None


def _find_titles(sections: dict[str, list[str]]) -> list[str]:
    found: dict[str, str] = {}
    for line in sections.get("header", [])[:8] + sections.get("experience", []) + sections.get("summary", [])[:3]:
        if len(line) > 160:  # long bullet text, not a job heading
            continue
        if re.match(r"^\s*[•\-*▪●◦‣]", line):
            continue
        for m in _TITLE_RX.finditer(line):
            title = re.sub(r"\s+", " ", m.group(1)).strip()
            # a bare noun like "Manager" is too vague to search for
            if " " not in title and title.lower() not in ("developer", "accountant", "recruiter", "programmer"):
                continue
            found.setdefault(title.lower(), title.title() if title.islower() or title.isupper() else title)
    return list(found.values())[:4]


def years_of_experience(sections: dict[str, list[str]], today: date | None = None) -> float | None:
    everything = " ".join(line for lines in sections.values() for line in lines)
    m = re.search(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+[\w\-]+){0,3}\s+experience",
                  everything, re.I)
    if m:
        return float(m.group(1))
    today = today or date.today()
    spans = []
    for line in sections.get("experience", []):
        for g in (x.groups() for x in _RANGE_RX.finditer(line)):
            start = int(g[2]) * 12 + _month(g[0], g[1], 1)
            end = today.year * 12 + today.month if g[3] else int(g[6]) * 12 + _month(g[4], g[5], 12)
            end = min(end, today.year * 12 + today.month)
            if start <= end:
                spans.append((start, end))
    if not spans:
        return None
    months, last = 0, 0
    for start, end in sorted(spans):  # merge overlaps so parallel roles aren't counted twice
        start = max(start, last)
        if end > start:
            months += end - start
            last = end
    return round(months / 12, 1)


def _month(name: str | None, number: str | None, default: int) -> int:
    if name:
        return _MONTHS[name.lower()[:3]]
    if number and 1 <= int(number) <= 12:
        return int(number)
    return default


def _listed_skills(lines: list[str]) -> list[str]:
    """Whatever the user listed under Skills, including things the taxonomy doesn't know."""
    out = []
    for line in lines:
        line = re.sub(r"^[^:]{2,35}:\s*", "", line.strip().lstrip("•-*▪●◦‣ "))  # drop "Languages:" prefix
        for item in re.split(r"\s*[,;|•·●▪]\s*|\s{3,}", line):
            item = item.strip(" .-–()")
            if 1 < len(item) <= 35 and len(item.split()) <= 4 and re.search(r"[A-Za-z]", item):
                out.append(item)
    return out


def parse_resume(text: str) -> dict:
    sec = split_sections(text)
    header = sec.get("header", [])
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    skills: dict[str, str] = {s.lower(): s for s in extract_skills(text)}
    for s in _listed_skills(sec.get("skills", [])):
        for known in extract_skills(s) or [s]:
            skills.setdefault(known.lower(), known)

    top = " \n ".join(header[:10] or lines[:10])
    location = next((c for c in CITIES if re.search(rf"\b{re.escape(c)}\b", top, re.I)), None)
    name = _find_name(header)
    education = next((l for l in sec.get("education", []) if re.search(
        r"bachelor|master|b\.?\s?tech|m\.?\s?tech|b\.?\s?e\b|b\.?sc|m\.?sc|bca|mca|mba|bba|b\.?com|m\.?com|ph\.?d|"
        r"diploma|degree", l, re.I)), None) or (sec.get("education") or [None])[0]
    years = years_of_experience(sec)

    profile = {
        "full_name": name,
        "email": _find_email(text),
        "phone": _find_phone(lines),
        "location": location,
        "linkedin_url": _find_url(text, r"linkedin\.com/in/[A-Za-z0-9_\-%]+"),
        "github_url": _find_url(text, r"github\.com/[A-Za-z0-9_\-]+"),
        "years_experience": None if years is None else (int(years) if years == int(years) else years),
        "education_summary": education,
        "job_titles": _find_titles(sec),
        "skills": list(skills.values())[:40],
        "experience": "\n".join(sec.get("experience", []))[:3000],
        "projects": "\n".join(sec.get("projects", []))[:1500],
        "certifications": ", ".join(sec.get("certifications", []))[:500],
    }
    return {k: v for k, v in profile.items() if v not in (None, "", [])}
