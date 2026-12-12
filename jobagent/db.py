from __future__ import annotations

import enum
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Enum, ForeignKey, Integer, LargeBinary, String, Text,
                        UniqueConstraint, create_engine)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from .config import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    profile: Mapped[dict] = mapped_column(JSON, default=dict)  # confirmed resume-extracted profile
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("canonical_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    canonical_key: Mapped[str] = mapped_column(String(512))  # dedupe key across sources
    company: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(Text)
    platform: Mapped[str] = mapped_column(String(64))
    match_score: Mapped[float | None]
    raw: Mapped[dict] = mapped_column(JSON, default=dict)


class AppStatus(str, enum.Enum):
    QUEUED = "queued"
    AUTH_REQUIRED = "auth_required"
    AWAITING_OTP = "awaiting_otp"
    FILLING = "filling"
    AWAITING_ANSWERS = "awaiting_answers"
    AWAITING_REVIEW = "awaiting_review"
    DRAFT = "draft"
    APPROVED = "approved"
    SUBMITTING = "submitting"
    SUBMITTED = "submitted"
    ASSISTED = "assisted"          # user must finish restricted steps manually
    NEEDS_ATTENTION = "needs_attention"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Application(Base):
    __tablename__ = "applications"
    # Never apply twice to the same vacancy
    __table_args__ = (UniqueConstraint("user_id", "job_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"))
    status: Mapped[AppStatus] = mapped_column(Enum(AppStatus), default=AppStatus.QUEUED)
    resume_path: Mapped[str | None] = mapped_column(Text)
    cover_letter: Mapped[str | None] = mapped_column(Text)
    form_schema: Mapped[list] = mapped_column(JSON, default=list)   # detected FieldSpecs
    filled_values: Mapped[dict] = mapped_column(JSON, default=dict)  # field_id -> value
    pending_questions: Mapped[list] = mapped_column(JSON, default=list)
    confirmation_ref: Mapped[str | None] = mapped_column(Text)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    job: Mapped[Job] = relationship()


class ApplicationQuestionTemplate(Base):
    """Canonical question categories with example phrasings, used for matching."""
    __tablename__ = "application_question_templates"
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(64), unique=True)
    examples: Mapped[list] = mapped_column(JSON, default=list)
    sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    value_type: Mapped[str] = mapped_column(String(32), default="text")


class UserApplicationAnswer(Base):
    __tablename__ = "user_application_answers"
    __table_args__ = (UniqueConstraint("user_id", "category", "question"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    question: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(64), index=True)
    answer: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))  # resume | user_prompt | manual_edit
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    # auto = fill silently; suggest = prefill but flag in review; ask = always ask
    reuse_permission: Mapped[str] = mapped_column(String(16), default="suggest")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserPlatformCredential(Base):
    """Account connection metadata. NEVER holds a password: passwords are used
    in-memory for a single login and discarded."""
    __tablename__ = "user_platform_credentials"
    __table_args__ = (UniqueConstraint("user_id", "platform"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    platform: Mapped[str] = mapped_column(String(64))
    username: Mapped[str | None] = mapped_column(String(320))
    auth_method: Mapped[str] = mapped_column(String(32), default="password_login")  # oauth | password_login
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserPlatformSession(Base):
    __tablename__ = "user_platform_sessions"
    __table_args__ = (UniqueConstraint("user_id", "platform"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    platform: Mapped[str] = mapped_column(String(64))
    encrypted_state: Mapped[bytes | None] = mapped_column(LargeBinary)  # Fernet(storage_state)
    status: Mapped[str] = mapped_column(String(16), default="none")  # active | expired | none
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserConsentRecord(Base):
    __tablename__ = "user_consent_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    consent_type: Mapped[str] = mapped_column(String(64))  # store_session | auto_fill | submit_application
    scope: Mapped[str | None] = mapped_column(String(255))  # e.g. platform or application id
    granted: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApplicationReviewRecord(Base):
    __tablename__ = "application_review_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id"), index=True)
    snapshot: Mapped[dict] = mapped_column(JSON)  # exactly what the user saw
    decision: Mapped[str] = mapped_column(String(16))  # approved | draft | cancelled
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


engine = create_engine(settings.database_url, future=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def init_db(eng=engine) -> None:
    Base.metadata.create_all(eng)
