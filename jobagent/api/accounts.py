"""Account self-service: change password, export all data, delete the account."""
from __future__ import annotations

import logging
import shutil

from django.contrib.auth.hashers import make_password
from django.db import models, transaction
from pydantic import BaseModel, SecretStr

from ..applications.sessions import broker
from ..models import ApplicationReviewRecord, Job, User
from ..security import password_problem
from .auth import make_token, password_throttle
from .views import ApiError, body, resume_dir

log = logging.getLogger("jobagent.accounts")


class PasswordChange(BaseModel):
    current_password: SecretStr
    new_password: SecretStr


class PasswordConfirm(BaseModel):
    password: SecretStr


def _confirm(uid: int, password: str) -> User:
    key = f"user:{uid}"
    if password_throttle.blocked(key):
        raise ApiError(429, "Too many attempts. Try again in 15 minutes.")
    u = User.objects.get(pk=uid)
    if not u.check_password(password):
        password_throttle.fail(key)
        raise ApiError(403, "Wrong password")
    password_throttle.reset(key)
    return u


def change_password(request, uid):
    data = body(request, PasswordChange)
    new = data.new_password.get_secret_value()
    u = _confirm(uid, data.current_password.get_secret_value())
    if new == data.current_password.get_secret_value():
        raise ApiError(400, "Choose a password different from the current one")
    problem = password_problem(new, u.email)
    if problem:
        raise ApiError(400, problem)
    u.password = make_password(new)
    u.save(update_fields=["password"])
    log.info("password changed", extra={"user": uid})
    # every token issued before this point is now invalid; hand back a fresh one for this device
    return {"status": "changed", "token": make_token(u.id, u.password)}


def delete_account(request, uid):
    data = body(request, PasswordConfirm)
    u = _confirm(uid, data.password.get_secret_value())
    with transaction.atomic():
        u.delete()  # cascades to answers, applications, matches, sessions, credentials, consents...
    shutil.rmtree(resume_dir(uid), ignore_errors=True)
    broker.notifications.pop(uid, None)
    log.info("account deleted", extra={"user": uid})
    return {"status": "deleted"}


def _rows(model, **flt) -> list[dict]:
    skip = {f.name for f in model._meta.concrete_fields if isinstance(f, models.BinaryField)}
    return [{k: v for k, v in r.items() if k not in skip}
            for r in model.objects.filter(**flt).values()]


def export_data(request, uid):
    """Everything we hold about the user, as one JSON document. Secrets (password hash, encrypted
    browser sessions) are deliberately left out."""
    u = User.objects.get(pk=uid)
    out: dict = {"account": {"email": u.email, "created_at": u.created_at, "profile": u.profile or {}}}
    for rel in User._meta.related_objects:
        if rel.auto_created and not rel.concrete and (rel.one_to_many or rel.one_to_one):
            out[rel.related_model._meta.db_table] = _rows(rel.related_model, **{rel.field.name: uid})
    for a in out.get("applications", []):
        a["job"] = next(iter(_rows(Job, pk=a["job_id"])), None)
        a["reviews"] = _rows(ApplicationReviewRecord, application_id=a["id"])
    out["resume_files"] = sorted(f.name for f in resume_dir(uid).glob("*")) if resume_dir(uid).exists() else []
    return out

