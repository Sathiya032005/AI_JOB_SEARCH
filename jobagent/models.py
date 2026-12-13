from __future__ import annotations

from django.contrib.auth.base_user import AbstractBaseUser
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
    status = models.CharField(max_length=16, default="new")  # new | applied | hidden
    found_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "job_matches"
        constraints = [models.UniqueConstraint(fields=["user", "job"], name="one_match_per_job")]


class UserSearchPreference(models.Model):
    user = models.OneToOneField(User, models.CASCADE, primary_key=True)
    data = models.JSONField(default=dict)  # titles, location, companies, links

    class Meta:
        db_table = "user_search_preferences"
