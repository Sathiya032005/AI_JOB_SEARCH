"""Tailored resumes, letters and messages, built only from the confirmed profile.

The builder selects and orders what the user wrote. A model may reword lines, and each reworded line
is checked: adding or losing a number, skill or name sends that line back to the original."""
from __future__ import annotations

import hashlib
import html
import io
import re

from ..assist import ai
from ..jobs.matching import lexical_similarity, title_similarity
from ..jobs.taxonomy import extract_skills
from . import coach

KINDS = {"resume": "Resume", "cover_letter": "Cover letter", "recruiter_email": "Email to a recruiter",
         "linkedin_message": "LinkedIn connection message", "follow_up": "Follow-up after applying",
         "statement_of_purpose": "Statement of purpose"}
CONTACT = ("email", "phone", "location", "linkedin_url", "github_url", "portfolio_url")
_BULLET = re.compile(r"^\s*[•\-*▪●–]\s*")
_WEAK = re.compile(r"^(responsible for|worked on|helped|involved in|assisted|participated in|duties included|tasked with)\b", re.I)


def parse_entries(text: str) -> list[dict]:
    """'Company line / bullets' text -> [{"heading": [...], "bullets": [...]}]."""
    out: list[dict] = []
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        clean = _BULLET.sub("", line).strip()
        if _BULLET.match(line) or (len(clean) > 75 and out) or (clean.endswith(".") and out):
            if not out:
                out.append({"heading": [], "bullets": []})
            out[-1]["bullets"].append(clean)
        elif out and not out[-1]["bullets"]:
            out[-1]["heading"].append(clean)
        else:
            out.append({"heading": [clean], "bullets": []})
    return out


def _relevance(text: str, keywords: set[str], job_text: str) -> float:
    return 3 * len(keywords & {s.lower() for s in extract_skills(text)}) + lexical_similarity(text, job_text)


def build_resume(profile: dict, *, company: str = "", title: str = "", description: str = "",
                 tags: list[str] | None = None) -> dict:
    kws = [k for k, _ in coach._job_keywords(title, description, tags)] if title else []
    skills = coach._as_list(profile.get("skills"))
    covered = [k for k in kws if coach._has(profile, k)]
    missing = [k for k in kws if k not in covered]
    low = {k.lower() for k in covered}
    first = [s for s in skills if s.lower() in low or low & {x.lower() for x in extract_skills(s)}]
    evidenced = [k for k in covered if k.lower() not in {s.lower() for s in first}
                 and not any(k.lower() in {x.lower() for x in extract_skills(s)} for s in first)]
    job_text = f"{title}\n{description}"

    experience, projects = parse_entries(profile.get("experience")), parse_entries(profile.get("projects"))
    if title:  # jobs stay in the order written; only the bullets inside each, and the projects, move
        for e in experience + projects:
            e["bullets"].sort(key=lambda b: -_relevance(b, low, job_text))
        projects.sort(key=lambda e: -_relevance(" ".join(e["heading"] + e["bullets"]), low, job_text))

    titles = coach._as_list(profile.get("job_titles"))
    wanted = max(titles, key=lambda t: title_similarity([t], title)) if titles and title else (titles or [""])[0]
    held = coach.held_title(profile, title)
    headline = held or (f"Target role: {wanted}" if wanted else "")
    years = coach._years(profile)
    top = (first + evidenced or skills)[:5]
    bits = []
    if years:
        bits.append((f"{held} with " if held else "") + f"{coach._fmt_years(years)} year{'' if years == 1 else 's'} of experience.")
    elif held:
        bits.append(f"{held}.")
    if top:  # listed skills say nothing about how long each was used, so the years stay out of this sentence
        bits.append(f"Skills include {_join(top[:4])}.")
    if wanted and not held:
        bits.append(f"Looking for a role as {wanted}.")
    if profile.get("education_summary"):
        bits.append(f"Education: {coach._trim(profile['education_summary'])}.")
    return {
        "name": str(profile.get("full_name") or ""), "headline": headline,
        "contact": [str(profile[k]) for k in CONTACT if profile.get(k)],
        "summary": str(profile.get("summary") or "") or " ".join(bits),
        "skills": first + evidenced + [s for s in skills if s not in first],
        "experience": experience, "projects": projects,
        "education": str(profile.get("education") or profile.get("education_summary") or ""),
        "certifications": str(profile.get("certifications") or ""),
        "keywords": {"covered": covered, "missing": missing},
    }


def _a(noun: str) -> str:
    return f"{'an' if noun[:1].lower() in 'aeiou' else 'a'} {noun}"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


# ------------------------------------------------------------ AI wording
def _names(text: str) -> set[str]:
    """Capitalised words that aren't at the start of a sentence: companies, tools, places."""
    return {w.lower() for w in re.findall(r"(?<![.!?:•]\s)(?<!^)(?<!\n)\b[A-Z][A-Za-z0-9+#]{2,}", text)}


def grounded(new: str, evidence: str) -> bool:
    """True when `new` holds no number, skill or name that `evidence` doesn't."""
    numbers = lambda t: set(re.findall(r"\d+(?:\.\d+)?", t.replace(",", "")))
    known = set(re.findall(r"[a-z0-9+#]+", evidence.lower()))
    skills = {s.lower() for s in extract_skills(new)} - {s.lower() for s in extract_skills(evidence)}
    return numbers(new) <= numbers(evidence) and not skills and _names(new) <= known


def same_facts(old: str, new: str) -> bool:
    """Nothing added and nothing lost: models like to drop the result from 'cut travel time by 20%'."""
    count = lambda t: sorted(re.findall(r"\d+(?:\.\d+)?", t.replace(",", "")))
    return grounded(new, old) and count(new) == count(old) and set(extract_skills(old)) <= set(extract_skills(new)) \
        and _names(old) <= set(re.findall(r"[a-z0-9+#]+", new.lower()))


_LINES = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "string"}}}, "required": ["lines"]}


def polish(content: dict, provider: ai.Provider | None) -> int:
    """Improve grammar and verbs of the summary and first bullets, in place. Returns how many lines changed."""
    if not provider:
        return 0
    slots = [(content, "summary")] if content["summary"] else []
    for e in content["experience"] + content["projects"]:
        slots += [(e["bullets"], i) for i in range(len(e["bullets"]))]
    slots = slots[:9]
    old = [box[k] for box, k in slots]
    if not old:
        return 0
    try:
        out = ai.chat_json(provider, "You edit resume lines. Fix grammar, start bullets with a strong verb and cut filler. Keep every fact, number and result. "
                           "Never add a number, tool, employer, result or skill. Return the same number of lines in the same order.",
                           "\n".join(f"{i + 1}. {t}" for i, t in enumerate(old)), _LINES, 900)["lines"]
    except ai.AIUnavailable:
        return 0
    if not isinstance(out, list) or len(out) != len(old):
        return 0
    changed = 0
    for (box, k), before, after in zip(slots, old, out):
        after = re.sub(r"^\s*(?:\d+[.)]\s+|[•\-*]\s*)", "", str(after)).strip()
        if after and after != before and 0.4 * len(before) <= len(after) <= 1.6 * len(before) + 20 and same_facts(before, after):
            box[k] = after
            changed += 1
    return changed


# --------------------------------------------------------------- quality
def check_resume(c: dict) -> dict:
    """Completeness score and concrete fixes. These are formatting and content checks, not a hiring prediction."""
    bullets = [b for e in c.get("experience", []) + c.get("projects", []) for b in e.get("bullets", [])]
    tests = [("Name", bool(c.get("name")), 10), ("Email", any("@" in x for x in c.get("contact", [])), 10),
             ("Phone", any(sum(ch.isdigit() for ch in x) >= 8 and "/" not in x for x in c.get("contact", [])), 10),
             ("Summary", len(c.get("summary", "")) >= 40, 10), ("At least 5 skills", len(c.get("skills", [])) >= 5, 15),
             ("Experience or projects", bool(bullets or c.get("experience") or c.get("projects")), 20),
             ("Education", bool(c.get("education")), 10),
             ("Results with numbers", any(re.search(r"\d", b) for b in bullets), 15)]
    tips = [f"Add: {name.lower()}." for name, ok, _ in tests if not ok]
    weak = [b for b in bullets if _WEAK.search(b)]
    tips += [f'Start with what you did: "{b[:70]}"' for b in weak[:3]]
    tips += [f'Shorten this line to under 220 characters: "{b[:60]}…"' for b in bullets if len(b) > 220][:2]
    kw = c.get("keywords") or {}
    total = len(kw.get("covered", [])) + len(kw.get("missing", []))
    return {"score": sum(w for _, ok, w in tests if ok), "checks": [{"name": n, "ok": ok} for n, ok, _ in tests], "tips": tips,
            "keyword_coverage": round(100 * len(kw["covered"]) / total) if total else None}


# ---------------------------------------------------------- one-tap fixes
_PAST = {"managing": "Managed", "building": "Built", "developing": "Developed", "designing": "Designed", "creating": "Created", "writing": "Wrote",
         "testing": "Tested", "maintaining": "Maintained", "leading": "Led", "running": "Ran", "planning": "Planned", "preparing": "Prepared",
         "handling": "Handled", "training": "Trained", "supporting": "Supported", "monitoring": "Monitored", "coordinating": "Coordinated",
         "analysing": "Analysed", "analyzing": "Analyzed", "deploying": "Deployed", "implementing": "Implemented", "organising": "Organised",
         "organizing": "Organized", "reviewing": "Reviewed", "documenting": "Documented", "installing": "Installed", "configuring": "Configured",
         "automating": "Automated", "teaching": "Taught", "selling": "Sold", "reporting": "Reported", "making": "Made", "tracking": "Tracked",
         "assembling": "Assembled", "programming": "Programmed", "integrating": "Integrated", "ensuring": "Ensured", "overseeing": "Oversaw"}
_DUTY = re.compile(r"^(?:i was |was )?(?:responsible for|tasked with|in charge of|duties included)\s+(\w+)\b", re.I)


def _stronger(line: str) -> str | None:
    """'Responsible for managing stock' -> 'Managed stock'. 'Helped build' stays: 'Built' would claim more than was said."""
    m = _DUTY.match(line)
    return _PAST[m.group(1).lower()] + line[m.end():] if m and m.group(1).lower() in _PAST else None


def _result_at(lines: list[str]) -> int | None:
    return next((i for i, b in enumerate(lines) if re.search(r"\d", b)), None)


def _once(items: list[str]) -> list[str]:
    out: dict[str, str] = {}
    for s in items:
        out.setdefault(s.lower().strip(), s)
    return list(out.values())


def _fix_id(kind: str, text: str) -> str:
    return f"{kind}:{hashlib.sha1(text.encode()).hexdigest()[:10]}"


def _fixes(c: dict, profile: dict) -> list[tuple[dict, object]]:
    """(what to show, how to change the content). Nothing here can add a fact, except a skill the user confirms."""
    out = []

    def add(kind, key, title, detail, change, confirm=False, before=None, after=None):
        out.append(({"id": _fix_id(kind, key), "kind": kind, "title": title, "detail": detail, "confirm": confirm, "before": before, "after": after}, change))

    contact = [str(x).lower() for x in c.get("contact", [])]
    for field, label in (("email", "email address"), ("phone", "phone number")):
        value = str(profile.get(field) or "").strip()
        has = any("@" in x for x in contact) if field == "email" else any(sum(ch.isdigit() for ch in x) >= 8 and "/" not in x for x in contact)
        if value and not has:
            add("contact", field + value, f"Add your {label}", "It is on your profile but not on this resume.", lambda v=value: c["contact"].insert(0, v), after=value)
    for box in ("experience", "projects"):
        for e in c.get(box, []):
            lines, name = e["bullets"], (e["heading"] or ["this entry"])[0][:60]
            for i, line in enumerate(lines):
                if new := _stronger(line):
                    add("verb", f"{name}{i}{line}", "Start with what you did", name, lambda ls=lines, old=line, new=new: ls.__setitem__(ls.index(old), new), before=line, after=new)
            best = _result_at(lines)
            if best:  # looked up again when applied, because another fix may have reworded the line
                add("order", name + lines[best], "Put the line with a result first", name, lambda ls=lines: ls.insert(0, ls.pop(_result_at(ls))), after=lines[best])
    repeats = len(c.get("skills", [])) - len(_once(c.get("skills", [])))
    if repeats:
        add("repeat", "|".join(c["skills"]), "Remove repeated skills", f"{repeats} listed twice", lambda: c.__setitem__("skills", _once(c["skills"])))
    kw = c.get("keywords") or {}
    listed = {s.lower() for s in c.get("skills", [])}
    for k in [k for k in kw.get("missing", []) if k.lower() not in listed][:12]:
        def change(k=k):
            c["skills"].append(k)
            c["keywords"]["missing"].remove(k)
            c["keywords"]["covered"].append(k)
        add("keyword", k, f"Add {k}", "The job asks for it. Add it only if you have really used it.", change, confirm=True, after=k)
    return out


def list_fixes(c: dict, profile: dict) -> list[dict]:
    return [f for f, _ in _fixes(c, profile)]


def apply_fixes(c: dict, profile: dict, ids: list[str], confirmed: bool) -> int:
    """Apply the chosen fixes in place and return how many were applied. A skill needs the user's confirmation."""
    done = 0
    for f, change in _fixes(c, profile):
        if f["id"] in ids and (confirmed or not f["confirm"]):
            change()
            done += 1
    return done


# -------------------------------------------------------------- messages
def build_message(kind: str, profile: dict, *, company: str, title: str, description: str = "",
                  provider: ai.Provider | None = None) -> tuple[str, str]:
    """(text, 'template' or 'ai')."""
    name = str(profile.get("full_name") or "[Your name]")
    kws = [k for k, _ in coach._job_keywords(title, description, None)]
    have = [k for k in kws if coach._has(profile, k)][:4]
    years = coach._years(profile)
    role = coach.held_title(profile, title)
    skills = _join(have or coach._as_list(profile.get("skills"))[:3] or ["[your main skills]"])
    length = f"{coach._fmt_years(years)} year{'' if years == 1 else 's'} of experience" if years and years >= 1 else ""
    who = (f"I am {_a(role)}" + (f" with {length}" if length else "")) if role else f"I have {length}" if length else "I am looking for my next role"
    proof = coach._bullet_evidence(profile, have, 2)
    if kind == "linkedin_message":
        text = f"Hi, I saw the {title} opening at {company}. {who}, and I have worked with {skills}. I'd be glad to connect."
        text = text if len(text) <= 300 else f"Hi, I saw the {title} opening at {company} and I'd be glad to connect."[:300]
    elif kind == "recruiter_email":
        text = (f"Subject: {title} at {company}\n\nHello,\n\nI am interested in the {title} role at {company}. {who}, and I have worked with {skills}."
                + (f" {proof[0]}" if proof else "") + "\n\nMy resume is attached. Could we talk about the role this week or next?\n\n"
                f"Thank you,\n{name}\n{profile.get('phone') or ''}".rstrip())
    elif kind == "follow_up":
        text = (f"Subject: Following up on my application for {title}\n\nHello,\n\nI applied for the {title} role at {company} and wanted to check "
                f"whether you need anything else from me. I am still interested, and my experience with {skills} fits what you described.\n\n"
                f"Thank you for your time,\n{name}")
    else:
        edu = profile.get("education_summary")
        text = "\n\n".join(x for x in (
            f"I am applying for {title}" + (f" at {company}" if company else "") + ".",
            f"{who}." + (f" I hold {coach._trim(edu)}." if edu else "") + f" My work so far has centred on {skills}.",
            ("Two examples from my work: " if len(proof) > 1 else "One example: ") + " ".join(proof) if proof else "",
            "[Say why this programme or role matters to you, in your own words.]",
            f"{name}") if x)
    if provider and kind != "linkedin_message":
        facts = f"{profile}\n{company}\n{title}\n{text}"
        try:
            new = ai.chat(provider, "Rewrite the message so it reads naturally and specifically. Keep the greeting, any 'Subject:' line, the "
                          "sign-off and anything in [square brackets]. Use only facts in the message. No new claims, numbers or skills. "
                          "Reply with the message only.", text, max_tokens=450)
            new = re.sub(r"(?im)^(subject:\s*)(?:(?:re|fwd?)\s*:\s*)+", r"\1", new)  # it is not a reply to anything
            if 0.5 * len(text) <= len(new) <= 1.7 * len(text) and grounded(new, facts) and name in new:
                return new, "ai"
        except ai.AIUnavailable:
            pass
    return text, "template"


# ---------------------------------------------------------------- export
def clean_content(kind: str, data: dict) -> dict:
    """Only the known fields, as plain text, with sane sizes: this is user-edited input."""
    s = lambda v, n=4000: str(v or "").replace("\x00", "")[:n]
    lst = lambda v, n, m=300: [s(x, m) for x in (v if isinstance(v, list) else [])[:n] if s(x).strip()]
    if kind != "resume":
        return {"text": s(data.get("text"), 12000)}
    entries = lambda v: [{"heading": lst(e.get("heading"), 6), "bullets": lst(e.get("bullets"), 30, 1000)}
                         for e in (v if isinstance(v, list) else [])[:30] if isinstance(e, dict)]
    kw = data.get("keywords") if isinstance(data.get("keywords"), dict) else {}
    return {"name": s(data.get("name"), 200), "headline": s(data.get("headline"), 200), "contact": lst(data.get("contact"), 8),
            "summary": s(data.get("summary")), "skills": lst(data.get("skills"), 80, 80), "experience": entries(data.get("experience")),
            "projects": entries(data.get("projects")), "education": s(data.get("education")),
            "certifications": s(data.get("certifications")),
            "keywords": {"covered": lst(kw.get("covered"), 60, 80), "missing": lst(kw.get("missing"), 60, 80)}}


def _sections(c: dict):
    yield "Summary", "text", c.get("summary")
    yield "Skills", "text", ", ".join(c.get("skills") or [])
    yield "Experience", "entries", c.get("experience")
    yield "Projects", "entries", c.get("projects")
    yield "Education", "text", c.get("education")
    yield "Certifications", "text", c.get("certifications")


# Every style is one column of plain text in the same order, so applicant tracking systems read them alike.
# name, look, fonts for the PDF, font for Word, text size, line height, accent colour, space above headings, extra CSS
STYLES = {
    "classic": ("Classic", "Black headings with a thin line", "'Segoe UI',Calibri,Arial", "Calibri", 11, 1.45, "111111", 14, "h2{border-bottom:1px solid #999}"),
    "modern": ("Modern", "Blue headings and more space", "'Segoe UI',Calibri,Arial", "Calibri", 10.5, 1.5, "1F4E8C", 18,
               "h1{font-size:24pt;font-weight:600}h2{font-size:11pt;letter-spacing:.06em;text-transform:uppercase;border-bottom:2px solid #1F4E8C}"),
    "compact": ("Compact", "Small text and tight lines, to stay on one page", "Arial,Helvetica", "Arial", 9.5, 1.3, "111111", 8,
                "h1{font-size:16pt}h2{font-size:10.5pt;margin-bottom:3px;border-bottom:1px solid #bbb}p{margin-bottom:4px}ul{margin-bottom:4px}"),
    "serif": ("Formal", "A serif font with a centred name, for law, finance and academia", "Georgia,'Times New Roman'", "Times New Roman", 11, 1.4, "111111", 14,
              "h1,h1~p:not(h2~p){text-align:center}h2{font-variant:small-caps;border-bottom:1px solid #111}"),
}


def to_docx(kind: str, c: dict, style: str = "classic") -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor
    _, _, _, font, size, spacing, colour, above, _ = STYLES[style]
    d = Document()
    d.styles["Normal"].font.name, d.styles["Normal"].font.size = font, Pt(size)
    d.styles["Normal"].paragraph_format.line_spacing = 1.0 if spacing < 1.4 else 1.1
    d.styles["Normal"].paragraph_format.space_after = Pt(3 if spacing < 1.4 else 6)
    for name in ("Title", "Heading 1"):
        h = d.styles[name]
        h.font.name, h.font.color.rgb = font, RGBColor.from_string(colour)
        if h.element.rPr is not None and (fonts := h.element.rPr.find(qn("w:rFonts"))) is not None:
            for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):  # the theme font would win over the name
                fonts.attrib.pop(qn(f"w:{a}"), None)
    d.styles["Heading 1"].font.size = Pt(size + 2)
    d.styles["Heading 1"].paragraph_format.space_before = Pt(above)
    if kind == "resume":
        d.add_heading(c.get("name") or "Resume", 0)
        if c.get("headline"):
            d.add_paragraph().add_run(c["headline"]).bold = True
        d.add_paragraph(" | ".join(c.get("contact") or []))
        if style == "serif":
            for p in d.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for title, how, value in _sections(c):
            if not value:
                continue
            d.add_heading(title, 1)
            if how == "text":
                d.add_paragraph(value)
                continue
            for e in value:
                for i, h in enumerate(e["heading"]):
                    d.add_paragraph().add_run(h).bold = i == 0
                for b in e["bullets"]:
                    d.add_paragraph(b, style="List Bullet")
    else:
        for para in c["text"].split("\n\n"):
            d.add_paragraph(para)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def to_html(kind: str, c: dict, style: str = "classic") -> str:
    e = html.escape
    _, _, fonts, _, size, spacing, colour, above, extra = STYLES[style]
    css = (f"body{{font:{size}pt/{spacing} {fonts},'Nirmala UI','Noto Sans',sans-serif;color:#111;background:#fff;margin:0}}"
           f"h1{{font-size:20pt;margin:0;color:#{colour}}}h2{{font-size:12pt;margin:{above}px 0 6px;padding-bottom:2px;color:#{colour}}}"
           "p{margin:0 0 8px;white-space:pre-line}ul{margin:2px 0 8px;padding-left:18px}li{margin-bottom:2px;break-inside:avoid}.e{margin-bottom:6px}" + extra)
    if kind != "resume":
        body = "".join(f"<p>{e(p)}</p>" for p in c["text"].split("\n\n"))
    else:
        body = f"<h1>{e(c.get('name') or 'Resume')}</h1><p><b>{e(c.get('headline') or '')}</b></p><p>{e(' | '.join(c.get('contact') or []))}</p>"
        for title, how, value in _sections(c):
            if value and how == "text":
                body += f"<h2>{title}</h2><p>{e(value)}</p>"
            elif value:
                body += f"<h2>{title}</h2>" + "".join(
                    "<div class=e>" + "".join(f"<div>{'<b>' + e(h) + '</b>' if i == 0 else e(h)}</div>" for i, h in enumerate(x["heading"]))
                    + ("<ul>" + "".join(f"<li>{e(b)}</li>" for b in x["bullets"]) + "</ul>" if x["bullets"] else "") + "</div>" for x in value)
    return f"<!doctype html><meta charset=utf-8><title>{e(KINDS[kind])}</title><style>{css}</style>{body}"


async def to_pdf(uid: int, kind: str, c: dict, style: str = "classic") -> bytes:
    """Printed by the browser engine JobPilot already uses, so every script and the ₹ sign work."""
    from ..applications.sessions import browsers
    ctx = await browsers.open_context(uid, "document-export")
    try:
        await ctx.route("**/*", lambda r: r.abort())  # the page needs nothing from the network
        page = await ctx.new_page()
        await page.set_content(to_html(kind, c, style))
        return await page.pdf(format="A4", margin={"top": "16mm", "bottom": "16mm", "left": "16mm", "right": "16mm"})
    finally:
        await ctx.close()
