"""Intelligent Application Memory: categorise questions, reuse confirmed answers,
and never auto-reuse sensitive answers."""
from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import UserApplicationAnswer

# category -> (example phrasings, sensitive, value_type)
CATEGORIES: dict[str, tuple[list[str], bool, str]] = {
    "full_name": (["full name", "legal name", "your name"], False, "text"),
    "first_name": (["first name", "given name"], False, "text"),
    "last_name": (["last name", "surname", "family name"], False, "text"),
    "email": (["email", "e-mail address"], False, "email"),
    "phone": (["phone", "mobile number", "contact number"], False, "phone"),
    "current_location": (["current location", "current city", "where are you based"], False, "text"),
    "current_salary": (["current salary", "current ctc", "current compensation"], False, "money"),
    "expected_salary": (["expected salary", "expected ctc", "salary expectation", "desired compensation",
                         "expected annual salary"], False, "money"),
    "notice_period": (["notice period", "how soon can you join", "earliest start date", "joining time"], False, "text"),
    "relocation": (["willing to relocate", "open to relocation", "relocate"], False, "bool"),
    "linkedin_url": (["linkedin profile", "linkedin url"], False, "url"),
    "github_url": (["github profile", "github url"], False, "url"),
    "portfolio_url": (["portfolio", "personal website"], False, "url"),
    "years_experience": (["years of experience", "total experience", "how many years"], False, "number"),
    "education": (["highest qualification", "education", "degree"], False, "text"),
    "cover_letter": (["cover letter"], False, "text"),
    # --- sensitive: never reused silently ---
    "work_authorisation": (["authorized to work", "authorised to work", "work authorization", "legally eligible to work",
                            "right to work"], True, "bool"),
    "visa_sponsorship": (["require sponsorship", "visa sponsorship", "need a visa"], True, "bool"),
    "criminal_history": (["convicted", "criminal", "felony"], True, "text"),
    "disability": (["disability", "disabled"], True, "text"),
    "demographic_gender": (["gender", "sex"], True, "text"),
    "demographic_race": (["race", "ethnicity"], True, "text"),
    "veteran_status": (["veteran", "military service"], True, "text"),
    "legal_declaration": (["i certify", "i declare", "attest", "true and complete"], True, "bool"),
}

# Question pairs that look alike but must not share answers.
_DISAMBIGUATORS = [
    ("current_salary", re.compile(r"\b(current|present|last drawn)\b", re.I)),
    ("expected_salary", re.compile(r"\b(expect|expected|desired|asking)\b", re.I)),
]

SENSITIVE = {c for c, (_, s, _) in CATEGORIES.items() if s}


def normalise(text: str) -> str:
    text = re.sub(r"[*:?()\[\]]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Classification:
    category: str | None
    confidence: float
    sensitive: bool


def classify_question(question: str, llm=None) -> Classification:
    q = normalise(question)
    # Sensitive keywords win outright: better to over-ask than mis-answer.
    for cat in SENSITIVE:
        if any(ex in q for ex in CATEGORIES[cat][0]):
            return Classification(cat, 0.95, True)
    if "salary" in q or "ctc" in q or "compensation" in q:
        for cat, rx in _DISAMBIGUATORS:
            if rx.search(q):
                return Classification(cat, 0.9, False)
        return Classification(None, 0.4, False)  # ambiguous -> ask user
    best, score = None, 0.0
    for cat, (examples, sens, _) in CATEGORIES.items():
        for ex in examples:
            s = 100.0 if ex in q else fuzz.token_set_ratio(ex, q)
            if s > score:
                best, score = cat, s
    if score >= 85:
        return Classification(best, score / 100, best in SENSITIVE)
    if llm is not None:
        cat = llm.classify(question, list(CATEGORIES))
        if cat in CATEGORIES:
            return Classification(cat, 0.7, cat in SENSITIVE)
    return Classification(None, score / 100, False)


def validate_answer(category: str | None, answer: str) -> str | None:
    """Return an error message, or None if valid."""
    a = answer.strip()
    if not a:
        return "Answer cannot be empty"
    vtype = CATEGORIES.get(category or "", ([], False, "text"))[2]
    if vtype == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", a):
        return "Not a valid email address"
    if vtype == "url" and not re.match(r"https?://", a):
        return "URL must start with http:// or https://"
    if vtype == "phone" and len(re.sub(r"\D", "", a)) < 7:
        return "Phone number looks too short"
    if vtype == "number" and not re.fullmatch(r"\d+(\.\d+)?", a):
        return "Expected a number"
    if vtype == "money" and not re.search(r"\d", a):
        return "Expected an amount"
    return None


@dataclass
class Suggestion:
    answer: str
    category: str
    auto_fill: bool  # False => show to user / require explicit confirmation


class ApplicationMemory:
    def __init__(self, db: Session, user_id: int):
        self.db, self.user_id = db, user_id  # every query is scoped to user_id

    def _q(self):
        return select(UserApplicationAnswer).where(UserApplicationAnswer.user_id == self.user_id)

    def lookup(self, question: str, llm=None) -> Suggestion | None:
        c = classify_question(question, llm)
        if c.category is None:
            return None
        row = self.db.scalars(self._q().where(UserApplicationAnswer.category == c.category,
                                              UserApplicationAnswer.confirmed.is_(True))
                              .order_by(UserApplicationAnswer.updated_at.desc())).first()
        if row is None or row.reuse_permission == "ask":
            return None
        auto = (not c.sensitive) and row.reuse_permission == "auto" and c.confidence >= 0.85
        return Suggestion(row.answer, c.category, auto)

    def save(self, question: str, answer: str, *, source: str = "user_prompt",
             category: str | None = None, confirmed: bool = True) -> UserApplicationAnswer:
        cat = category or classify_question(question).category or "custom:" + normalise(question)[:56]
        if err := validate_answer(cat, answer):
            raise ValueError(err)
        perm = "ask" if cat in SENSITIVE else "auto"
        row = self.db.scalars(self._q().where(UserApplicationAnswer.category == cat,
                                              UserApplicationAnswer.question == question)).first()
        if row is None:
            row = UserApplicationAnswer(user_id=self.user_id, question=question, category=cat)
            self.db.add(row)
        row.answer, row.source, row.confirmed, row.reuse_permission = answer.strip(), source, confirmed, perm
        self.db.commit()
        return row

    def list(self):
        return list(self.db.scalars(self._q()))

    def update(self, answer_id: int, answer: str, reuse_permission: str | None = None):
        row = self.db.scalars(self._q().where(UserApplicationAnswer.id == answer_id)).one()
        if err := validate_answer(row.category, answer):
            raise ValueError(err)
        row.answer, row.source = answer.strip(), "manual_edit"
        if reuse_permission:
            if row.category in SENSITIVE and reuse_permission == "auto":
                raise ValueError("Sensitive answers cannot be set to auto-reuse")
            row.reuse_permission = reuse_permission
        self.db.commit()
        return row

    def delete(self, answer_id: int) -> None:
        row = self.db.scalars(self._q().where(UserApplicationAnswer.id == answer_id)).one()
        self.db.delete(row)
        self.db.commit()
