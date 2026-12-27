from __future__ import annotations

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.utils import timezone


class User(AbstractBaseUser):
    email = models.EmailField(max_length=320, unique=True)
    profile = models.JSONField(default=dict)  # confirmed resume-extracted profile
    created_at = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = "email"

    class Meta:
        db_table = "users"


class Job(models.Model):
    canonical_key = models.CharField(max_length=64, unique=True)  # dedupe key across sources
    company = models.TextField()
    title = models.TextField()
    location = models.TextField(null=True)
    url = models.TextField()
    platform = models.CharField(max_length=64)
    match_score = models.FloatField(null=True)
    raw = models.JSONField(default=dict)

    class Meta:
        db_table = "jobs"


class AppStatus(models.TextChoices):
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
    MANUAL = "manual"              # only tracked here: the user applies outside JobPilot


class Stage(models.TextChoices):
    """Where the application stands for the user. AppStatus is about the form automation only."""
    SAVED = "saved"
    SHORTLISTED = "shortlisted"
    RESUME_READY = "resume_ready"
    IN_PROGRESS = "in_progress"
    APPLIED = "applied"
    ASSESSMENT = "assessment"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    INTERVIEW_COMPLETED = "interview_completed"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    ARCHIVED = "archived"


class Application(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    job = models.ForeignKey(Job, models.PROTECT)
    status = models.CharField(max_length=20, choices=AppStatus.choices, default=AppStatus.QUEUED)
    resume_path = models.TextField(null=True)
    cover_letter = models.TextField(null=True)
    form_schema = models.JSONField(default=list)   # detected FieldSpecs
    filled_values = models.JSONField(default=dict)  # field_id -> value
    pending_questions = models.JSONField(default=list)
    confirmation_ref = models.TextField(null=True)
    failure_reason = models.TextField(null=True)
    submitted_at = models.DateTimeField(null=True)
    updated_at = models.DateTimeField(auto_now=True)
    stage = models.CharField(max_length=24, choices=Stage.choices, default=Stage.IN_PROGRESS)
    notes = models.TextField(default="", blank=True)
    recruiter = models.TextField(default="", blank=True)
    interview_at = models.DateTimeField(null=True)
    follow_up_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "applications"
        # Never apply twice to the same vacancy
        constraints = [models.UniqueConstraint(fields=["user", "job"], name="one_application_per_job")]


class UserApplicationAnswer(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    question = models.TextField()
    category = models.CharField(max_length=64, db_index=True)
    answer = models.TextField()
    source = models.CharField(max_length=32)  # resume | user_prompt | manual_edit
    confirmed = models.BooleanField(default=False)
    # auto = fill silently; suggest = prefill but flag in review; ask = always ask
    reuse_permission = models.CharField(max_length=16, default="suggest")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "user_application_answers"
        constraints = [models.UniqueConstraint(fields=["user", "category", "question"], name="one_answer_per_question")]


class UserPlatformCredential(models.Model):
    """Account connection metadata. NEVER holds a password: passwords are used
    in-memory for a single login and discarded."""
    user = models.ForeignKey(User, models.CASCADE)
    platform = models.CharField(max_length=64)
    username = models.TextField(null=True)
    auth_method = models.CharField(max_length=32, default="password_login")  # oauth | password_login
    connected_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "user_platform_credentials"
        constraints = [models.UniqueConstraint(fields=["user", "platform"], name="one_credential_per_platform")]


class UserPlatformSession(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    platform = models.CharField(max_length=64)
    encrypted_state = models.BinaryField(null=True)  # Fernet(storage_state)
    status = models.CharField(max_length=16, default="none")  # active | expired | none
    expires_at = models.DateTimeField(null=True)
    last_verified_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "user_platform_sessions"
        constraints = [models.UniqueConstraint(fields=["user", "platform"], name="one_session_per_platform")]


class UserConsentRecord(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    consent_type = models.CharField(max_length=64)  # store_session | auto_fill | submit_application
    scope = models.TextField(null=True)  # e.g. platform or application id
    granted = models.BooleanField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "user_consent_records"


class ApplicationReviewRecord(models.Model):
    application = models.ForeignKey(Application, models.CASCADE)
    snapshot = models.JSONField()  # exactly what the user saw
    decision = models.CharField(max_length=16)  # approve | draft | cancel
    decided_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "application_review_records"


class JobMatch(models.Model):
    """A job found for one user, with why it matched."""
    user = models.ForeignKey(User, models.CASCADE)
    job = models.ForeignKey(Job, models.CASCADE)
    score = models.IntegerField()
    matched = models.JSONField(default=list)
    missing = models.JSONField(default=list)
    note = models.TextField(default="")
    status = models.CharField(max_length=16, default="new")  # new | saved | applied | hidden
    found_at = models.DateTimeField(default=timezone.now)    # last time a search returned it
    first_seen = models.DateTimeField(default=timezone.now)  # first time
    details = models.JSONField(default=dict)  # score breakdown, category, reasons

    class Meta:
        db_table = "job_matches"
        constraints = [models.UniqueConstraint(fields=["user", "job"], name="one_match_per_job")]


class UserSearchPreference(models.Model):
    user = models.OneToOneField(User, models.CASCADE, primary_key=True)
    data = models.JSONField(default=dict)  # titles, location, companies, links

    class Meta:
        db_table = "user_search_preferences"


class ApplicationStageHistory(models.Model):
    application = models.ForeignKey(Application, models.CASCADE, related_name="history")
    from_stage = models.CharField(max_length=24, default="", blank=True)
    to_stage = models.CharField(max_length=24)
    note = models.TextField(default="", blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "application_stage_history"


class UserSettings(models.Model):
    """AI provider choice, match weights and automation options."""
    user = models.OneToOneField(User, models.CASCADE, primary_key=True)
    data = models.JSONField(default=dict)

    class Meta:
        db_table = "user_settings"


class CareerDocument(models.Model):
    """A tailored resume, cover letter or message. Only an approved one can be exported."""
    user = models.ForeignKey(User, models.CASCADE)
    job = models.ForeignKey(Job, models.SET_NULL, null=True)
    kind = models.CharField(max_length=24)
    title = models.TextField()
    content = models.JSONField(default=dict)
    source = models.CharField(max_length=16, default="template")  # template | ai
    approved_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "career_documents"


class InterviewSession(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    job = models.ForeignKey(Job, models.SET_NULL, null=True)
    kind = models.CharField(max_length=16)
    questions = models.JSONField(default=list)
    answers = models.JSONField(default=list)  # one per answered question, with its feedback
    created_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "interview_sessions"


class KnowledgeDocument(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    title = models.TextField()
    text = models.TextField()
    source_url = models.TextField(default="", blank=True)
    category = models.CharField(max_length=40, default="notes")
    tags = models.JSONField(default=list)
    published_on = models.DateField(null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "knowledge_documents"


class KnowledgeChunk(models.Model):
    """Searchable pieces of one user's own profile, matched jobs and documents."""
    user = models.ForeignKey(User, models.CASCADE)
    kind = models.CharField(max_length=16)  # profile | job | document
    ref = models.CharField(max_length=40)   # e.g. match id
    position = models.IntegerField()
    title = models.TextField()
    url = models.TextField(default="", blank=True)
    text = models.TextField()
    sha = models.CharField(max_length=64)
    embedding = models.JSONField(null=True)
    embed_model = models.CharField(max_length=80, default="", blank=True)

    class Meta:
        db_table = "knowledge_chunks"
        constraints = [models.UniqueConstraint(fields=["user", "kind", "ref", "position"], name="one_chunk_per_position")]


class CompanyFollow(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    name = models.CharField(max_length=200)
    careers_url = models.TextField(default="", blank=True)
    notes = models.TextField(default="", blank=True)
    openings = models.JSONField(default=list)
    history = models.JSONField(default=list)  # [{"date", "count"}], newest last
    checked_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "company_follows"
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="follow_company_once")]


class Notification(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    kind = models.CharField(max_length=32)
    title = models.TextField()
    body = models.TextField(default="", blank=True)
    page = models.CharField(max_length=32, default="", blank=True)  # app page to open
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "notifications"
        indexes = [models.Index(fields=["user", "-created_at"], name="notif_user_recent")]


class AutomationRun(models.Model):
    """One row per user, task and period. Inserting it claims the run, so nothing runs twice."""
    user = models.ForeignKey(User, models.CASCADE)
    task = models.CharField(max_length=32)
    period = models.CharField(max_length=40)
    result = models.TextField(default="", blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "automation_runs"
        constraints = [models.UniqueConstraint(fields=["user", "task", "period"], name="one_run_per_period")]


class AuditLog(models.Model):
    user = models.ForeignKey(User, models.CASCADE)
    action = models.CharField(max_length=64)
    detail = models.TextField(default="", blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "audit_log"


class EmployerBoard(models.Model):
    """A public job board that is read once a day for everyone. The list of boards is companies.DIRECTORY."""
    key = models.CharField(max_length=120, unique=True)  # 'greenhouse:acme'
    name = models.CharField(max_length=120)
    total = models.IntegerField(default=0)
    refreshed_at = models.DateTimeField(null=True)
    tried_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=60, default="", blank=True)

    class Meta:
        db_table = "employer_boards"


class EmployerJob(models.Model):
    """An opening from an employer board. Not user data: rows go when the employer removes the posting."""
    board = models.ForeignKey(EmployerBoard, models.CASCADE, related_name="jobs")
    url = models.TextField()
    title = models.TextField()
    company = models.TextField()
    location = models.TextField(default="", blank=True)
    remote = models.BooleanField(default=False)
    posted = models.CharField(max_length=10, default="", blank=True)
    description = models.TextField(default="", blank=True)
    tags = models.JSONField(default=list)
    search = SearchVectorField(null=True)

    class Meta:
        db_table = "employer_jobs"
        indexes = [GinIndex(fields=["search"], name="employer_jobs_search")]


class RoadmapProgress(models.Model):
    """One topic the user is learning or has finished. A topic shared by several roadmaps counts in all of them."""
    user = models.ForeignKey(User, models.CASCADE)
    topic = models.CharField(max_length=60)
    status = models.CharField(max_length=10)  # learning | done
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "roadmap_progress"
        constraints = [models.UniqueConstraint(fields=["user", "topic"], name="one_status_per_topic")]


class PracticeRound(models.Model):
    """A timed set of multiple-choice questions: an aptitude round, a gym level or a roadmap check."""
    user = models.ForeignKey(User, models.CASCADE)
    kind = models.CharField(max_length=10)  # aptitude | gym | check
    topic = models.CharField(max_length=60, default="", blank=True)
    level = models.IntegerField(default=0)
    questions = models.JSONField(default=list)
    answers = models.JSONField(default=list)  # the chosen option per question, null when skipped
    seconds = models.IntegerField()  # time allowed for the whole round
    correct = models.IntegerField(default=0)
    stars = models.IntegerField(default=0)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "practice_rounds"
        indexes = [models.Index(fields=["user", "kind", "level"], name="practice_user_kind")]
