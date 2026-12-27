"""Endpoints for roadmaps, timed practice and the plan for one job."""
from __future__ import annotations

import functools
from typing import Literal

from django.urls import path
from pydantic import BaseModel, Field

from ..jobs import employers
from ..prep import practice, ready, roadmaps
from .views import ApiError, body, route


def _errors(fn):
    @functools.wraps(fn)
    def call(*args, **kw):
        try:
            return fn(*args, **kw)
        except (practice.PracticeError, roadmaps.RoadmapError) as e:
            raise ApiError(e.status, e.detail) from None
    return call


def list_roadmaps(request, uid):
    return roadmaps.listing(uid)


@_errors
def get_roadmap(request, uid, roadmap_id):
    return roadmaps.detail(uid, roadmap_id)


class TopicIn(BaseModel):
    topic: str = Field(max_length=60)
    status: Literal["", "learning", "done"]


@_errors
def set_topic(request, uid):
    d = body(request, TopicIn)
    return roadmaps.set_topic(uid, d.topic, d.status)


@_errors
def start_check(request, uid, module):
    return practice.start_check(uid, module, roadmaps.module_quiz(module))


def overview(request, uid):
    return practice.overview(uid)


class RoundIn(BaseModel):
    kind: Literal["aptitude", "gym"]
    section: Literal["mixed", "quant", "reasoning", "verbal", "data"] = "mixed"
    count: int = Field(10, ge=5, le=30)
    difficulty: int = Field(2, ge=1, le=4)
    level: int = Field(1, ge=1, le=practice.LEVELS)


@_errors
def start_round(request, uid):
    d = body(request, RoundIn)
    return practice.start_level(uid, d.level) if d.kind == "gym" else practice.start_aptitude(uid, d.section, d.count, d.difficulty)


@_errors
def get_round(request, uid, round_id):
    return practice.get(uid, round_id)


class ChoiceIn(BaseModel):
    index: int = Field(ge=0, le=100)
    choice: str | None = Field(None, max_length=300)


@_errors
def answer(request, uid, round_id):
    d = body(request, ChoiceIn)
    return practice.answer(uid, round_id, d.index, d.choice)


@_errors
def finish(request, uid, round_id):
    return practice.finish(uid, round_id)


def get_ready(request, uid, match_id):
    out = ready.plan(uid, match_id)
    if out is None:
        raise ApiError(404, "Job not found")
    return out


def employer_jobs(request, uid):
    return employers.status()


urlpatterns = [
    path("me/roadmaps", route(GET=list_roadmaps)),
    path("me/roadmaps/topic", route(PUT=set_topic)),
    path("me/roadmaps/check/<slug:module>", route(POST=start_check)),
    path("me/roadmaps/<slug:roadmap_id>", route(GET=get_roadmap)),
    path("me/practice", route(GET=overview, POST=start_round)),
    path("me/practice/<int:round_id>", route(GET=get_round)),
    path("me/practice/<int:round_id>/answer", route(POST=answer)),
    path("me/practice/<int:round_id>/finish", route(POST=finish)),
    path("me/jobs/<int:match_id>/ready", route(GET=get_ready)),
    path("me/employer-jobs", route(GET=employer_jobs)),
]
