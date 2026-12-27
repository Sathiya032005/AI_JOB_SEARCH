"""Endpoints for the interview coach."""
from __future__ import annotations

import asyncio
import functools
from typing import Literal

from asgiref.sync import sync_to_async
from django.urls import path
from pydantic import BaseModel, Field

from ..assist import ai
from ..prep import interview
from .views import ApiError, body, route, user_settings

_ID = Field(None, ge=1, le=2**63 - 1)


def _errors(fn):
    @functools.wraps(fn)
    def call(*args, **kw):
        try:
            return fn(*args, **kw)
        except interview.InterviewError as e:
            raise ApiError(e.status, e.detail) from None
    return call


class StartIn(BaseModel):
    kind: Literal["mixed", "technical", "hr", "project", "aptitude", "coding"]
    match_id: int | None = _ID
    application_id: int | None = _ID
    count: int = Field(6, ge=3, le=15)


@_errors
def start(request, uid):
    d = body(request, StartIn)
    return interview.start(uid, d.kind, d.count, d.match_id, d.application_id)


def list_sessions(request, uid):
    return interview.list_sessions(uid)


@_errors
def get_session(request, uid, session_id):
    return interview.state(interview.get(uid, session_id))


@_errors
def delete_session(request, uid, session_id):
    interview.delete(uid, session_id)
    return {"status": "deleted"}


class AnswerIn(BaseModel):
    index: int = Field(ge=0, le=100)
    answer: str = Field(max_length=8000)


def _comments(choice: str, question: dict, answer: str, profile: dict) -> dict:
    return interview.ai_comments(ai.resolve(choice), question, answer, profile)


async def answer(request, uid, session_id):
    """The scored answer is saved first. A slow or broken model can then neither lose it nor hold a lock."""
    d = body(request, AnswerIn)
    question, feedback, rest = await sync_to_async(_errors(interview.answer))(uid, session_id, d.index, d.answer)
    if interview.wants_ai(question, feedback):
        choice = (await sync_to_async(user_settings)(uid)).get("ai", "auto")
        if choice != "off":
            profile = await sync_to_async(interview._profile)(uid)
            comments = await asyncio.to_thread(_comments, choice, question, d.answer, profile)
            if comments:
                await sync_to_async(interview.add_comments)(uid, session_id, d.index, comments)
                feedback = {**feedback, **comments}
    return {"feedback": feedback, "follow_up": interview.follow_up(question, feedback), **rest}


@_errors
def follow_up(request, uid, session_id):
    d = body(request, AnswerIn)
    return interview.answer_follow_up(uid, session_id, d.index, d.answer)


@_errors
def finish(request, uid, session_id):
    return interview.finish(uid, session_id)


@_errors
def get_report(request, uid, session_id):
    return interview.report(uid, session_id)


def progress(request, uid):
    return interview.progress(uid)


@_errors
def prep(request, uid):
    raw = request.GET.get("match_id", "")
    if raw and not (raw.isascii() and raw.isdigit() and len(raw) <= 18):
        raise ApiError(400, "match_id must be a number")
    return interview.prep(uid, int(raw) if raw else None)


urlpatterns = [
    path("me/interviews", route(GET=list_sessions, POST=start)),
    path("me/interviews/progress", route(GET=progress)),
    path("me/interviews/prep", route(GET=prep)),
    path("me/interviews/<int:session_id>", route(GET=get_session, DELETE=delete_session)),
    path("me/interviews/<int:session_id>/answer", route(POST=answer)),
    path("me/interviews/<int:session_id>/follow-up", route(POST=follow_up)),
    path("me/interviews/<int:session_id>/finish", route(POST=finish)),
    path("me/interviews/<int:session_id>/report", route(GET=get_report)),
]
