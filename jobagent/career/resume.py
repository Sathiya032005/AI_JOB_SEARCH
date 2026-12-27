"""Read a resume (PDF or DOCX) and pull out the details needed to search and match jobs.

Everything here is a *suggestion*: the user checks and saves it before it is used to
fill any application. Nothing is invented; a field that is not found stays empty."""
from __future__ import annotations

import re
import unicodedata
import zipfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

from ..jobs.taxonomy import CITIES, extract_skills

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
    text = clean_text(text)
    if len(text.strip()) < 30:
        raise ResumeError("No text found in the resume. A scanned image can't be read; export a text PDF or DOCX.")
    return text


def clean_text(text: str) -> str:
    """Undo common extraction artefacts: ligatures, odd spaces, zero-width characters, repeated lines."""
    text = unicodedata.normalize("NFKC", text.replace("\x00", ""))
    text = re.sub(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]", "", text)
    text = re.sub(r"[\u2022\u25cf\u25aa\u25a0\uf0b7\uf0a7\uf076\u2023\u25e6]", "\u2022", text)  # bullets
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", "\n").replace("\x0c", "\n")
    text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text)  # words hyphenated across a line break
    out: list[str] = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line and out and line == out[-1] and len(line) > 12:  # text boxes are stored twice in DOCX
            continue
        out.append(line)
    return "\n".join(out)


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
        parts = (sorted(n for n in names if re.fullmatch(r"word/header\d*\.xml", n)) + ["word/document.xml"]
                 + sorted(n for n in names if re.fullmatch(r"word/footer\d*\.xml", n)))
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
    "skills": r"(technical |key |core |it |professional )?(skills?( (&|and) \w+)?|competencies|technologies|expertise)"
              r"|skill set|tech(nical)? stack|areas of expertise|tools( (&|and) technologies)?|technical proficiency",
    "experience": r"(work |professional |employment |relevant |career )?(experience|history)|employment( history)?"
                  r"|internships?|work history|professional background",
    "education": r"education(al)?( (background|qualifications?|details))?|academics?|(academic )?qualifications?"
                 r"|academic (record|profile|details)",
    "projects": r"(academic |personal |key |selected |major )?projects?( (&|and) \w+)?",
    "certifications": r"(certifications?|certificates|licen[cs]es|courses|training)( (&|and) \w+)?",
    "other": r"(achievements|awards|honou?rs|languages|interests|hobbies|declaration|references|personal details|"
             r"personal information|extra[- ]?curricular( activities)?|volunteer(ing)?( experience)?|publications|"
             r"activities|strengths)( (&|and) \w+)?",
}


def _heading(line: str) -> str | None:
    s = line.strip().strip(":•-–—|#_* ").lower()
    if re.fullmatch(r"\w(?:\s{1,2}\w){3,}", s):
        # "E D U C A T I O N" / "W O R K  E X P E R I E N C E": letter-spaced headings from some PDFs
        joined = re.sub(r"\s+", "", s)
        return next((k for k, rx in _HEADINGS.items() if re.fullmatch(rx.replace(" ", " ?"), joined)), None)
    s = re.sub(r"\s+", " ", s)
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
        m = re.match(r"^(technical skills|key skills|core skills|it skills|skills|technologies|tools)\s*[:\-–]\s*(.+)$",
                     line, re.I)
        if m:
            sections.setdefault("skills", []).append(m.group(2))
            continue
        sections[current].append(line)
    return sections


# ----------------------------------------------------------------- fields
_TITLE_NOUNS = (r"engineer|developer|analyst|manager|designer|scientist|consultant|specialist|executive|associate|"
                r"administrator|architect|intern|tester|lead|coordinator|accountant|recruiter|writer|strategist|"
                r"marketer|officer|programmer|representative|technician|assistant|trainer|teacher|nurse|director|head|owner|agent|operator|advisor|controller|auditor|planner|buyer|producer|editor|marketer|evangelist|tutor|lecturer|professor|pharmacist|counsellor|supervisor")
_TITLE_MODIFIERS = (r"senior|sr\.?|junior|jr\.?|principal|staff|chief|associate|assistant|graduate|trainee|software|"
                    r"web|full[- ]?stack|front[- ]?end|back[- ]?end|data|business|product|project|program|qa|test|"
                    r"devops|cloud|machine learning|ml|ai|mobile|android|ios|ui/?ux|ui|ux|graphic|digital|marketing|"
                    r"social media|content|seo|ppc|amazon|e-?commerce|sales|account|hr|human resources|financial|"
                    r"finance|operations|supply chain|customer (?:support|success|service)|technical|support|system|"
                    r"systems|network|security|database|python|java|\.net|react|node(?:\.js)?|php|salesforce|sap|"
                    r"power bi|automation|research|quality|brand|performance|growth|solutions?|it|"
                    r"robotics?|mechatronics|mechanical|electrical|electronics|embedded|firmware|hardware|iot|vlsi|controls?|"
                    r"computer vision|deep learning|site reliability|platform|application|infrastructure|civil|chemical|"
                    r"aerospace|automotive|manufacturing|production|process|maintenance|field|site|design|simulation")
_TITLE_RX = re.compile(rf"(?<![A-Za-z])((?:(?:{_TITLE_MODIFIERS})[ \-/]+){{0,3}}(?:{_TITLE_NOUNS}))(?![A-Za-z])", re.I)

_MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_DATE = r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\s,'’\-]*|(\d{1,2})\s*[/.]\s*)?((?:19|20)\d{2})"
_RANGE_RX = re.compile(rf"{_DATE}\s*(?:-|–|—|to|till)\s*(?:(present|current|now|till date|date)|{_DATE})", re.I)


_KNOWN_TLDS = ("com", "org", "net", "edu", "gov", "io", "co", "in", "ai", "dev", "app", "me", "info", "biz", "uk",
               "us", "ca", "au", "de", "fr", "sg", "ae", "tech", "xyz", "online", "cloud")
_EMAIL_RX = re.compile(r"[A-Za-z0-9][A-Za-z0-9._%+\-]*@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
_DEGREE_RX = (r"bachelor|master|b\.?\s?tech|m\.?\s?tech|b\.?\s?e\b|m\.?\s?e\b|b\.?\s?sc|m\.?\s?sc|bca|mca|mba|bba|"
              r"b\.?\s?com|m\.?\s?com|b\.?\s?a\b|m\.?\s?a\b|ph\.?\s?d|doctorate|diploma|degree|pgdm|b\.?\s?arch|"
              r"b\.?\s?pharm|mbbs|llb|llm|\bssc\b|\bhsc\b|higher secondary|intermediate")
_DEGREE_RANK = [(r"ph\.?\s?d|doctorate", 5), (r"master|m\.?\s?tech|m\.?\s?sc|mca|mba|pgdm|m\.?\s?com|\bm\.?\s?[ea]\b|llm", 4),
                (r"bachelor|b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|bca|bba|b\.?\s?com|\bb\.?\s?a\b|b\.?\s?arch|b\.?\s?pharm|mbbs|llb|degree", 3),
                (r"diploma", 2), (r"\bssc\b|\bhsc\b|higher secondary|intermediate", 1)]


def _find_email(text: str, header: str = "") -> str | None:
    text = re.sub(r"mailto:", " ", text, flags=re.I)
    found = []
    for scope in (header, text):
        for m in _EMAIL_RX.finditer(scope):
            e = m.group(0).rstrip(".")
            # "name@mail.comPhone": the PDF glued the next word on, so cut after a known ending
            domain = e.split("@", 1)[1]
            labels = domain.split(".")
            if labels[-1].lower() not in _KNOWN_TLDS and len(labels[-1]) > 3:
                for t in sorted(_KNOWN_TLDS, key=len, reverse=True):
                    if labels[-1].lower().startswith(t):
                        e = e[:len(e) - len(labels[-1]) + len(t)]
                        break
            found.append(e)
        if found:
            break
    return found[0] if found else None


def _find_phone(lines: list[str]) -> str | None:
    def scan(batch: list[str]) -> str | None:
        for line in batch:
            if "@" in line and len(line) > 90:
                continue
            for m in re.finditer(r"(?<![\w/])(\+?\(?\d[\d\s().\-]{7,18}\d)(?![\w/])", line):
                raw = m.group(1).strip()
                digits = re.sub(r"\D", "", raw)
                if not 10 <= len(digits) <= 15:
                    continue
                if re.search(r"(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}", raw) or re.fullmatch(r"(?:19|20)\d{6,}", digits):
                    continue
                if re.search(r"\d{4}-\d{2}-\d{2}|\d{2}[/.]\d{2}[/.]\d{4}", raw):  # a date, not a number
                    continue
                return re.sub(r"\s+", " ", raw)
        return None
    labelled = [l for l in lines[:25] if re.search(r"\b(phone|mobile|mob|tel|contact|cell|call|ph)\b", l, re.I)]
    return scan(labelled) or scan(lines[:15]) or scan(lines)


def _find_url(text: str, rx: str) -> str | None:
    m = re.search(rf"(?<![\w.@/-])(?:https?://)?(?:www\.|[a-z]{{2,3}}\.)?{rx}", text, re.I)
    if not m:
        return None
    url = m.group(0).rstrip("/.,);:")
    return url if url.lower().startswith("http") else "https://" + url


_SOCIAL_HOSTS = ("linkedin.", "github.", "gitlab.", "twitter.", "x.com", "facebook.", "instagram.", "google.", "gmail.",
                 "outlook.", "yahoo.", "hotmail.", "youtube.", "medium.", "leetcode.", "hackerrank.", "kaggle.",
                 "stackoverflow.", "wa.me")


def _find_portfolio(text: str, email: str | None) -> str | None:
    mail_host = (email or "@").split("@")[1].lower() if email else ""
    for m in re.finditer(r"(?<![\w@./-])((?:https?://)?(?:www\.)?[a-z0-9][a-z0-9\-]*(?:\.[a-z0-9\-]+)*\."
                         r"(?:com|io|dev|me|in|net|org|co|app|tech|xyz|ai|site|online|design|codes?)(?:/[\w\-./%?=&#]*)?)(?![\w@])",
                         text, re.I):
        url = m.group(1).rstrip("/.,);:")
        host = re.sub(r"^https?://|^www\.", "", url.lower()).split("/")[0]
        if any(h in host for h in _SOCIAL_HOSTS) or host == mail_host or "." not in host:
            continue
        if not url.lower().startswith("http") and not re.search(r"portfolio|www\.|\.dev|\.me\b|\.io\b|\.codes?\b", url, re.I):
            continue  # bare "foo.com" could be a company name; only trust obvious personal sites
        return url if url.lower().startswith("http") else "https://" + url
    return None


_NAME_STOP = re.compile(r"resume|curriculum|vitae|\bcv\b|contact|profile|summary|objective|address|email|e-mail|phone|"
                        r"mobile|page \d|confidential|portfolio|linkedin|github", re.I)


def _find_name(header: list[str]) -> str | None:
    for line in header[:8]:
        if "@" in line or re.search(r"https?://|www\.|\d", line):
            # "Ravi Kumar +91 9876543210" -> keep the part before the first digit/url
            line = re.split(r"[+(]?\d|https?://|www\.|\S+@", line)[0]
            line = re.sub(r"[\s:,\-|]*\b(?:phone|mobile|mob|tel|email|e-mail|contact|cell|ph)\b[\s:.]*$", "", line, flags=re.I)
        parts = re.split(r"\s*[|•·,]\s*|\s{3,}|\s+[-–—]\s+", line.strip())
        for s in parts[:2]:
            s = re.sub(r"^(?:full\s+)?name\s*[:\-]\s*", "", s.strip(), flags=re.I)
            s = re.sub(r"^(?:mr|mrs|ms|miss|dr|prof)\.?\s+", "", s, flags=re.I).strip()
            words = s.split()
            if not (1 < len(words) <= 5) or _NAME_STOP.search(s) or _TITLE_RX.search(s):
                continue
            if all(re.fullmatch(r"[^\W\d_][^\W\d_.'’\-]*\.?|[^\W\d_]\.", w) for w in words):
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


def _expand_years(line: str) -> str:
    """Jan'21 -> Jan 2021; 03/21 stays untouched (too ambiguous)."""
    return re.sub(r"\b((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?)\s*['’]\s*(\d{2})\b",
                  lambda m: f"{m.group(1)} 20{m.group(2)}", line, flags=re.I)


def years_of_experience(sections: dict[str, list[str]], today: date | None = None) -> float | None:
    everything = " ".join(line for k, lines in sections.items() if k not in ("education", "other") for line in lines)
    m = re.search(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s+and\s+\d{1,2}\s+months?)?(?:\s+of)?"
                  r"(?:\s+[\w\-/&]+){0,4}?\s+(?:experience|exp\b)", everything, re.I)
    if not m:
        m = re.search(r"experience\s*(?:of|:|-)\s*(?:over|around|about|more than)?\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)",
                      everything, re.I)
    if m and float(m.group(1)) <= 50:
        return float(m.group(1))
    today = today or date.today()
    # Date ranges under Experience; if the resume has no such heading, use everything except education.
    lines = sections.get("experience") or [l for k, ls in sections.items()
                                           if k not in ("education", "other", "projects", "certifications") for l in ls]
    spans = []
    for line in lines:
        for g in (x.groups() for x in _RANGE_RX.finditer(_expand_years(line))):
            start = int(g[2]) * 12 + _month(g[0], g[1], 1)
            end = today.year * 12 + today.month if g[3] else int(g[6]) * 12 + _month(g[4], g[5], 12)
            end = min(end, today.year * 12 + today.month)
            if start <= end and end - start <= 12 * 50:
                spans.append((start, end))
    if not spans:
        if re.search(r"\bfreshers?\b|\bfresh graduate\b|entry[- ]level|recent graduate", everything, re.I):
            return 0.0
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


def _find_education(sec: dict[str, list[str]]) -> str | None:
    """The highest qualification listed, with the institution when it is on the same line."""
    lines = sec.get("education") or []
    candidates = [l for l in lines if re.search(_DEGREE_RX, l, re.I)]
    if not candidates:
        return lines[0] if lines else None

    def rank(l: str) -> int:
        return next((r for rx, r in _DEGREE_RANK if re.search(rx, l, re.I)), 0)
    best = max(candidates, key=lambda l: (rank(l), -candidates.index(l)))
    return best.lstrip("•-*▪ ").strip()[:200]


def parse_resume(text: str) -> dict:
    text = clean_text(text)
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
    education = _find_education(sec)
    years = years_of_experience(sec)

    email = _find_email(text, "\n".join(header[:12]))
    profile = {
        "full_name": name,
        "email": email,
        "phone": _find_phone(lines),
        "location": location,
        "linkedin_url": _find_url(text, r"linkedin\.com/(?:in|pub)/[A-Za-z0-9_\-%]+"),
        "github_url": _find_url(text, r"github\.com/(?!orgs/|features|about)[A-Za-z0-9_\-]+"),
        "portfolio_url": _find_portfolio(text, email),
        "years_experience": None if years is None else (int(years) if years == int(years) else years),
        "education_summary": education,
        "job_titles": _find_titles(sec),
        "skills": list(skills.values())[:40],
        "experience": "\n".join(sec.get("experience", []))[:3000],
        "projects": "\n".join(sec.get("projects", []))[:1500],
        "certifications": ", ".join(sec.get("certifications", []))[:500],
    }
    return {k: v for k, v in profile.items() if v not in (None, "", [])}
