"""Endpoints for followed companies."""
from __future__ import annotations

import asyncio

from asgiref.sync import sync_to_async
from django.db import IntegrityError, transaction
from django.urls import path
from pydantic import BaseModel, Field

from ..jobs import companies
from ..models import CompanyFollow
from .views import ApiError, body, route, user_settings


class CompanyIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    careers_url: str = Field("", max_length=500)
    notes: str = Field("", max_length=5000)


class CompanyEdit(BaseModel):
    careers_url: str | None = Field(None, max_length=500)
    notes: str | None = Field(None, max_length=5000)


def _own(uid: int, company_id: int) -> CompanyFollow:
    c = CompanyFollow.objects.filter(pk=company_id, user_id=uid).first()
    if c is None:
        raise ApiError(404, "Company not found")
    return c


def list_companies(request, uid):
    return companies.overview(uid, request.GET.get("q", "")[:200])


def _create(uid: int, name: str, url: str, notes: str) -> dict:
    taken = ApiError(400, f"You already follow {name}")
    mine = CompanyFollow.objects.filter(user_id=uid)
    if mine.filter(name__iexact=name).exists():
        raise taken
    if mine.count() >= companies.MAX_FOLLOWED:
        raise ApiError(400, f"You can follow up to {companies.MAX_FOLLOWED} companies. Remove one first.")
    try:
        with transaction.atomic():
            return companies.serialize(CompanyFollow.objects.create(user_id=uid, name=name, careers_url=url, notes=notes))
    except IntegrityError:
        raise taken from None


async def follow(request, uid):
    data = body(request, CompanyIn)
    name = " ".join(data.name.split())
    if not name:
        raise ApiError(422, "name: Enter the company name")
    url = await asyncio.to_thread(companies.check_link, data.careers_url)
    return await sync_to_async(_create)(uid, name, url, data.notes)


@transaction.atomic
def _update(uid: int, company_id: int, url: str | None, notes: str | None) -> dict:
    c = CompanyFollow.objects.select_for_update().filter(pk=company_id, user_id=uid).first()
    if c is None:
        raise ApiError(404, "Company not found")
    if url is not None and url != c.careers_url:  # another board: comparing with the old one would mark everything new
        c.careers_url, c.openings, c.history, c.checked_at = url, [], [], None
    if notes is not None:
        c.notes = notes
    c.save()
    return companies.serialize(c)


async def edit(request, uid, company_id):
    data = body(request, CompanyEdit)
    url = None if data.careers_url is None else await asyncio.to_thread(companies.check_link, data.careers_url)
    return await sync_to_async(_update)(uid, company_id, url, data.notes)


def unfollow(request, uid, company_id):
    if not CompanyFollow.objects.filter(pk=company_id, user_id=uid).delete()[0]:
        raise ApiError(404, "Company not found")
    return {"status": "deleted"}


async def _check(uid: int, c: CompanyFollow) -> CompanyFollow:
    board = companies.board_of(c.careers_url)
    if board is None:
        raise ApiError(400, "Openings can be checked for Greenhouse, Lever, Ashby and SmartRecruiters links only. "
                            "Open this company's careers page yourself.")
    try:
        found = await asyncio.to_thread(companies.fetch_openings, *board)
    except companies.BoardError as e:
        raise ApiError(400, str(e)) from None
    saved = await sync_to_async(companies.store_openings)(uid, c.id, c.careers_url, found)
    if saved is None:
        raise ApiError(404, "This company was changed or removed during the check")
    return saved


async def check(request, uid, company_id):
    c = await _check(uid, await sync_to_async(_own)(uid, company_id))
    return {**companies.serialize(c), "openings": companies.shown_openings(c)}


async def report(request, uid, company_id):
    c = await sync_to_async(_own)(uid, company_id)
    if c.checked_at is None and companies.board_of(c.careers_url):
        try:
            c = await _check(uid, c)
        except ApiError:
            pass  # the report still works from the user's matches
    out = await sync_to_async(companies.build_report)(uid, c)
    choice = (await sync_to_async(user_settings)(uid)).get("ai", "auto")
    out["about"], out["ai_analysis"] = await asyncio.gather(asyncio.to_thread(companies.wikipedia_about, c.name),
                                                            asyncio.to_thread(companies.analyse, out, choice))
    return out


def compare(request, uid):
    names = [n.strip()[:200] for n in request.GET.get("names", "").split(",")]
    names = list(dict.fromkeys(n for n in names if companies.jobsearch._norm(n)))  # 'Acme, Inc' leaves an empty 'Inc'
    if not 2 <= len(names) <= 5:
        raise ApiError(400, "Choose 2 to 5 companies to compare")
    return companies.compare(uid, names)


def directory(request):
    return companies.DIRECTORY


urlpatterns = [
    path("me/companies", route(GET=list_companies, POST=follow)),
    path("me/companies/compare", route(GET=compare)),
    path("me/companies/<int:company_id>", route(PATCH=edit, DELETE=unfollow)),
    path("me/companies/<int:company_id>/check", route(POST=check)),
    path("me/companies/<int:company_id>/report", route(GET=report)),
    path("companies/directory", route(public=True, GET=directory)),
]
