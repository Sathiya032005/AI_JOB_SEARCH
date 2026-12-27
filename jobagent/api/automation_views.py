"""Endpoints for automation settings, the briefing, the weekly report and the inbox."""
from __future__ import annotations

import asyncio
from typing import Annotated, Literal

from asgiref.sync import sync_to_async
from django.db import IntegrityError, transaction
from django.urls import path
from django.utils import timezone
from pydantic import BaseModel, Field, StrictBool, StrictInt

from ..background import automation, notify
from ..jobs import jobsearch
from ..models import AutomationRun, Notification
from . import views
from .views import ApiError, body, route, save_setting, user_settings


class AutomationSettings(BaseModel):
    enabled: StrictBool = False
    hour: StrictInt = Field(8, ge=0, le=23)
    timezone: str = Field("Asia/Kolkata", max_length=64)
    daily_search: StrictBool = True
    briefing: StrictBool = True
    weekly_report: StrictBool = True
    follow_ups: StrictBool = True
    watch_companies: StrictBool = True
    min_score: StrictInt = Field(60, ge=0, le=100)
    email: StrictBool = False
    telegram_chat_id: str = Field("", pattern=r"^(-?[0-9]{1,20})?$")


def _config(uid: int) -> dict:
    return automation.config(user_settings(uid))


def get_settings(request, uid):
    return {**_config(uid), "email_available": notify.email_available(), "telegram_available": notify.telegram_available(),
            "last_runs": automation.last_runs(uid)}


def put_settings(request, uid):
    data = body(request, AutomationSettings)
    automation.zone(data.timezone)
    # Fields that were not sent keep their value, so an older app can't switch new options back.
    save_setting(uid, "automation", {**_config(uid), **data.model_dump(exclude_unset=True)})
    return get_settings(request, uid)


class RunNow(BaseModel):
    task: Literal["daily_search", "briefing", "weekly_report"]


def _claim_manual(uid: int, task: str) -> AutomationRun:
    """At most once a minute: the free job sources ask not to be polled."""
    try:
        with transaction.atomic():
            return AutomationRun.objects.create(user_id=uid, task=task, result="Running",
                                                period=f"manual {timezone.now():%Y-%m-%d %H:%M}")
    except IntegrityError:
        raise ApiError(429, "This was just started. Wait a minute and try again.") from None


def _write_message(uid: int, cfg: dict, task: str) -> str:
    title, text = automation.compose(uid, cfg, task, timezone.now())
    notify.add(uid, task, title, text, "dashboard")
    return "Added to your inbox"


async def run_now(request, uid):
    """Results go to the inbox only. Email and Telegram are for the planned runs."""
    task = body(request, RunNow).task
    cfg = await sync_to_async(_config)(uid)
    found = await sync_to_async(views._candidate)(uid) if task == "daily_search" else None  # 400 without a profile
    run = await sync_to_async(_claim_manual)(uid, task)
    result = "Failed: stopped before it finished"
    try:
        if found:
            out = await jobsearch.search(*found, employer_jobs=True)
            out["results"] = await asyncio.to_thread(views.rescore, found[0], out["results"])
            stored = await sync_to_async(views._store_matches)(uid, out)
            result = await sync_to_async(automation.search_done)(uid, cfg, stored, out["sources"])
        else:
            result = await sync_to_async(_write_message)(uid, cfg, task)
    except automation.TaskError as e:
        result = f"Failed: {e}"
    finally:
        await sync_to_async(AutomationRun.objects.filter(pk=run.pk).update)(result=result)
    return {"result": result}


def get_briefing(request, uid):
    return automation.briefing(uid, _config(uid))


def get_weekly(request, uid):
    return automation.weekly_report(uid, _config(uid))


def inbox(request, uid):
    mine = Notification.objects.filter(user_id=uid)
    return {"unread": mine.filter(read=False).count(),
            "items": list(mine.order_by("-created_at", "-id").values("id", "kind", "title", "body", "page", "read", "created_at")[:50])}


class ReadIn(BaseModel):
    ids: list[Annotated[int, Field(ge=1, le=2**63 - 1)]] | None = Field(None, max_length=500)


def mark_read(request, uid):
    ids = body(request, ReadIn).ids if request.body else None
    rows = Notification.objects.filter(user_id=uid, read=False)
    (rows if ids is None else rows.filter(id__in=ids)).update(read=True)
    return {"unread": Notification.objects.filter(user_id=uid, read=False).count()}


urlpatterns = [
    path("me/automation", route(GET=get_settings, PUT=put_settings)),
    path("me/automation/run", route(POST=run_now)),
    path("me/briefing", route(GET=get_briefing)),
    path("me/reports/weekly", route(GET=get_weekly)),
    path("me/inbox", route(GET=inbox)),
    path("me/inbox/read", route(POST=mark_read)),
]
