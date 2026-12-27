"""Form understanding: detect fields via DOM + accessibility attributes, map them to
memory categories, fill them with Playwright. Avoids brittle hardcoded selectors by
tagging each detected control with a stable data attribute at scan time."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .memory import ApplicationMemory, classify_question

_SCAN_JS = r"""
() => {
  const out = [];
  const txt = el => (el && (el.innerText || el.textContent) || '').trim().replace(/\s+/g, ' ');
  const labelFor = el => {
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
    const lb = el.getAttribute('aria-labelledby');
    if (lb) return lb.split(/\s+/).map(id => txt(document.getElementById(id))).join(' ');
    if (el.id) { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) return txt(l); }
    const wrap = el.closest('label'); if (wrap) return txt(wrap);
    const fs = el.closest('fieldset'); if (fs && fs.querySelector('legend')) return txt(fs.querySelector('legend'));
    const grp = el.closest('[role=group],.field,.form-group,.application-question,div');
    return grp ? txt(grp).slice(0, 200) : (el.placeholder || el.name || '');
  };
  const seenRadio = new Set();
  let i = 0;
  for (const el of document.querySelectorAll('input,select,textarea')) {
    const type = (el.tagName === 'INPUT' ? (el.type || 'text') : el.tagName.toLowerCase());
    if (['hidden','submit','button','image','reset'].includes(type)) continue;
    const st = getComputedStyle(el);
    if (type !== 'file' && (st.display === 'none' || st.visibility === 'hidden')) continue;
    if (type === 'radio') { if (seenRadio.has(el.name)) continue; seenRadio.add(el.name); }
    const fid = 'f' + (i++);
    el.setAttribute('data-jobagent-id', fid);
    let options = [];
    if (type === 'select') options = [...el.options].map(o => o.text.trim()).filter(Boolean);
    if (type === 'radio') options = [...document.querySelectorAll(`input[type=radio][name="${CSS.escape(el.name)}"]`)]
        .map(r => { r.setAttribute('data-jobagent-group', fid); return labelFor(r) || r.value; });
    const fs = el.closest('fieldset');
    out.push({
      field_id: fid, kind: type, name: el.name || el.id || '',
      label: (type === 'radio' && fs && fs.querySelector('legend')) ? txt(fs.querySelector('legend')) : labelFor(el),
      description: el.getAttribute('aria-describedby')
          ? txt(document.getElementById(el.getAttribute('aria-describedby'))) : '',
      required: el.required || el.getAttribute('aria-required') === 'true' || /\*\s*$/.test(labelFor(el)),
      options,
    });
  }
  return out;
}
"""


@dataclass
class FieldSpec:
    field_id: str
    kind: str          # text | email | tel | textarea | select | checkbox | radio | file | ...
    name: str
    label: str
    description: str = ""
    required: bool = False
    options: list[str] = field(default_factory=list)
    category: str | None = None
    sensitive: bool = False

    def to_dict(self):
        return asdict(self)


@dataclass
class PendingQuestion:
    field_id: str
    question: str
    category: str | None
    sensitive: bool
    options: list[str]
    required: bool
    suggestion: str | None = None  # previously confirmed answer to offer (never auto-used if sensitive)


PROFILE_KEYS = {  # category -> key in user.profile (resume-extracted, user-confirmed)
    "full_name": "full_name", "first_name": "first_name", "last_name": "last_name", "email": "email",
    "phone": "phone", "current_location": "location", "linkedin_url": "linkedin_url",
    "github_url": "github_url", "portfolio_url": "portfolio_url", "years_experience": "years_experience",
    "education": "education_summary",
}


async def scan_form(page) -> list[FieldSpec]:
    raw = await page.evaluate(_SCAN_JS)
    specs = []
    for r in raw:
        s = FieldSpec(**r)
        c = classify_question(f"{s.label} {s.description}".strip() or s.name)
        s.category, s.sensitive = c.category, c.sensitive
        specs.append(s)
    return specs


def plan_fill(specs: list[FieldSpec], profile: dict, memory: ApplicationMemory
              ) -> tuple[dict[str, str], list[PendingQuestion]]:
    """Decide values for each field. Returns (values, pending questions). Never invents data."""
    values: dict[str, str] = {}
    pending: list[PendingQuestion] = []
    for s in specs:
        if s.kind == "file":
            continue  # resume upload handled separately
        if s.sensitive:
            sug = memory.lookup(s.label)
            pending.append(PendingQuestion(s.field_id, s.label, s.category, True, s.options, s.required,
                                           sug.answer if sug else None))
            continue
        val = None
        if s.category in PROFILE_KEYS and profile.get(PROFILE_KEYS[s.category]):
            val = str(profile[PROFILE_KEYS[s.category]])
        else:
            sug = memory.lookup(s.label)
            if sug and sug.auto_fill:
                val = sug.answer
            elif sug:
                pending.append(PendingQuestion(s.field_id, s.label, s.category, False, s.options, s.required,
                                               sug.answer))
                continue
        if val is not None and s.options:
            val = _match_option(val, s.options)
        if val is None:
            if s.required or s.category:
                pending.append(PendingQuestion(s.field_id, s.label, s.category, s.sensitive, s.options, s.required))
            continue
        values[s.field_id] = val
    return values, pending


def _match_option(value: str, options: list[str]) -> str | None:
    from rapidfuzz import process
    v = value.strip().lower()
    alias = {"true": "yes", "y": "yes", "false": "no", "n": "no"}
    v = alias.get(v, v)
    for o in options:
        if o.strip().lower() == v:
            return o
    best = process.extractOne(v, options, score_cutoff=85)
    return best[0] if best else None  # no confident match -> ask the user


async def apply_values(page, specs: list[FieldSpec], values: dict[str, str], resume_path: str | None):
    by_id = {s.field_id: s for s in specs}
    for fid, val in values.items():
        s = by_id[fid]
        loc = page.locator(f'[data-jobagent-id="{fid}"]')
        if s.kind == "select":
            await loc.select_option(label=val)
        elif s.kind == "checkbox":
            await loc.set_checked(val.lower() in ("yes", "true", "1", "checked"))
        elif s.kind == "radio":
            idx = s.options.index(val)
            await page.locator(f'[data-jobagent-group="{fid}"]').nth(idx).check()
        else:
            await loc.fill(val)
    if resume_path:
        for s in specs:
            if s.kind == "file" and ("resume" in s.label.lower() or "cv" in s.label.lower() or len(
                    [x for x in specs if x.kind == "file"]) == 1):
                await page.locator(f'[data-jobagent-id="{s.field_id}"]').set_input_files(resume_path)
                break


async def validate_form(page, specs: list[FieldSpec]) -> list[str]:
    """Return a list of problems: unanswered required fields + browser validity errors."""
    problems = []
    for s in specs:
        loc = page.locator(f'[data-jobagent-id="{s.field_id}"]')
        if s.kind == "radio":
            if s.required and not await page.locator(f'[data-jobagent-group="{s.field_id}"]:checked').count():
                problems.append(f"Unanswered required question: {s.label}")
            continue
        msg = await loc.evaluate("el => el.validationMessage")
        if msg:
            problems.append(f"{s.label or s.name}: {msg}")
    return problems
