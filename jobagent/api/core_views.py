"""Endpoints for the tracker, documents, assistant, knowledge base, skill gap and AI settings."""
from __future__ import annotations

import asyncio
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from asgiref.sync import sync_to_async
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.urls import path
from django.utils import timezone
from pydantic import AwareDatetime, BaseModel, Field

from ..applications import tracker
from ..applications import workflow as wf
from ..assist import ai, assistant, rag
from ..assist.guides import GUIDES
from ..career import documents, skillgap
from ..career.resume import MAX_BYTES, ResumeError, extract_text
from ..jobs.analytics import serialize_match
from ..jobs.jobsearch import safe_url
from ..jobs.matching import WEIGHTS, clean_weights
from ..models import Application, ApplicationStageHistory, AuditLog, CareerDocument, JobMatch, KnowledgeDocument, User
from ..security import is_public_url
from .views import MAX_RESUMES, ApiError, _coach_inputs, _looks_like, body, resume_dir, route, save_setting, user_settings

MAX_DOCUMENTS = 200
CATEGORIES = [("Artificial intelligence", "AI engineer"), ("Machine learning", "machine learning"), ("Data science", "data scientist"),
              ("Software engineering", "software engineer"), ("Robotics", "robotics"), ("Embedded systems", "embedded"), ("IoT", "iot"),
              ("Automation", "automation"), ("Cybersecurity", "security"), ("Aviation", "aviation"), ("Defence technology", "defense"),
              ("Research", "research"), ("Internships", "intern"), ("Graduate roles", "graduate"), ("Sustainability", "sustainability")]


def _own(model, uid: int, pk: int, what: str):
    row = (model.objects if isinstance(model, type) else model).filter(pk=pk, user_id=uid).first()
    if row is None:
        raise ApiError(404, f"{what} not found")
    return row


# ------------------------------------------------------------- jobs
def _match(uid: int, match_id: int) -> JobMatch:
    m = JobMatch.objects.select_related("job").filter(pk=match_id, user_id=uid).first()
    if m is None:
        raise ApiError(404, "Job not found")
    return m


def job_detail(request, uid, match_id):
    m = _match(uid, match_id)
    return {**serialize_match(m), "description": (m.job.raw or {}).get("description") or ""}


def compare_jobs(request, uid):
    ids = {int(x) for x in re.findall(r"\d{1,12}", request.GET.get("ids", ""))}
    if not 2 <= len(ids) <= 4:
        raise ApiError(400, "Choose 2 to 4 jobs to compare")
    rows = list(JobMatch.objects.filter(user_id=uid, id__in=ids).select_related("job"))
    if len(rows) != len(ids):
        raise ApiError(404, "Job not found")
    return assistant.compare([serialize_match(m) for m in sorted(rows, key=lambda m: -m.score)])


def job_categories(request):
    return [{"name": n, "query": q} for n, q in CATEGORIES]


def skill_gap(request, uid):
    return skillgap.analyze(uid, request.GET.get("target", ""))


# ---------------------------------------------------------- tracker
def list_tracker(request, uid):
    letters = tracker.letter_jobs(uid)
    return {"stages": [{"key": k, "label": v} for k, v in tracker.LABELS.items()],
            "items": [tracker.serialize(a, letters) for a in tracker.rows(uid)]}


class TrackIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=200)
    url: str = Field("", max_length=2000)
    location: str = Field("", max_length=200)
    stage: str = "saved"


def add_to_tracker(request, uid):
    d = body(request, TrackIn)
    if d.stage not in tracker.LABELS:
        raise ApiError(400, "Unknown stage")
    if d.url and (not safe_url(d.url) or not is_public_url(d.url)):
        raise ApiError(400, "Job link must be a public http:// or https:// address")
    job = wf.upsert_job(company=d.company.strip(), title=d.title.strip(), location=d.location.strip() or None, url=d.url)
    if Application.objects.filter(user_id=uid, job=job).exists():
        raise ApiError(409, "This job is already in your tracker")
    return tracker.serialize(tracker.track_job(uid, job.id, d.stage))


class TrackEdit(BaseModel):
    stage: str | None = None
    notes: str | None = Field(None, max_length=10000)
    recruiter: str | None = Field(None, max_length=500)
    interview_at: AwareDatetime | None = None
    follow_up_at: AwareDatetime | None = None
    note: str = Field("", max_length=1000)


def edit_tracked(request, uid, app_id):
    d = body(request, TrackEdit)
    a = Application.objects.select_related("job").filter(pk=app_id, user_id=uid).first()
    if a is None:
        raise ApiError(404, "Application not found")
    if d.stage is not None and d.stage not in tracker.LABELS:
        raise ApiError(400, "Unknown stage")
    fields = [f for f in ("notes", "recruiter", "interview_at", "follow_up_at") if f in d.model_fields_set]
    for f in fields:
        value = getattr(d, f)
        setattr(a, f, "" if value is None and f in ("notes", "recruiter") else value)
    if fields:
        a.save(update_fields=[*fields, "updated_at"])
    if d.stage:
        if d.stage in tracker.BEFORE | {"in_progress"}:  # not sent after all
            if a.stage in tracker.SENT and a.status != wf.AppStatus.SUBMITTED:
                a.submitted_at = None
                a.save(update_fields=["submitted_at"])
        tracker.set_stage(a, d.stage, d.note)
        sent = d.stage in tracker.SENT
        JobMatch.objects.filter(user_id=uid, job_id=a.job_id).exclude(status="hidden").update(status="applied" if sent else "saved")
    return tracker.serialize(a, tracker.letter_jobs(uid))


def tracker_history(request, uid, app_id):
    _own(Application, uid, app_id, "Application")
    return list(ApplicationStageHistory.objects.filter(application_id=app_id).order_by("-id")
                .values("from_stage", "to_stage", "note", "created_at"))


def tracker_csv(request, uid):
    return HttpResponse(tracker.to_csv(uid), content_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="applications.csv"'})


# -------------------------------------------------------- documents
def _doc(d: CareerDocument, full: bool = False) -> dict:
    out = {"id": d.id, "kind": d.kind, "kind_label": documents.KINDS[d.kind], "title": d.title, "source": d.source,
           "job": {"title": d.job.title, "company": d.job.company} if d.job else None,
           "approved": bool(d.approved_at), "updated_at": d.updated_at}
    if full:
        out["content"] = d.content
        if d.kind == "resume":
            out["check"] = documents.check_resume(d.content)
    return out


def list_documents(request, uid):
    return [_doc(d) for d in CareerDocument.objects.filter(user_id=uid).select_related("job").defer("content").order_by("-updated_at")]


class DocumentIn(BaseModel):
    kind: Literal["resume", "cover_letter", "recruiter_email", "linkedin_message", "follow_up", "statement_of_purpose"]
    match_id: int | None = None
    use_ai: bool = True


def _document_inputs(uid: int, d: DocumentIn):
    if CareerDocument.objects.filter(user_id=uid).count() >= MAX_DOCUMENTS:
        raise ApiError(400, f"You can keep up to {MAX_DOCUMENTS} documents. Delete some first.")
    if d.match_id is None and d.kind != "resume":
        raise ApiError(400, "Choose a job for this document")
    if d.match_id is None:
        profile = User.objects.get(pk=uid).profile or {}
        if not profile:
            raise ApiError(400, "Save your profile first")
        return profile, {"company": "", "title": "", "description": ""}, None, user_settings(uid).get("ai", "auto")
    profile, job = _coach_inputs(uid, d.match_id)
    return profile, job, _match(uid, d.match_id).job_id, user_settings(uid).get("ai", "auto")


def _write_document(kind: str, profile: dict, job: dict, choice: str, use_ai: bool) -> tuple[dict, str]:
    provider = ai.resolve(choice) if use_ai else None
    if kind == "resume":
        content = documents.build_resume(profile, **job)
        return content, "ai" if documents.polish(content, provider) else "template"
    if kind == "cover_letter":
        from ..career import coach
        r = coach.cover_letter(profile, use_ai=use_ai and choice != "off", choice=choice, **job)
        return {"text": r["cover_letter"]}, r["source"]
    text, source = documents.build_message(kind, profile, provider=provider, **job)
    return {"text": text}, source


async def create_document(request, uid):
    d = body(request, DocumentIn)
    profile, job, job_id, choice = await sync_to_async(_document_inputs)(uid, d)
    content, source = await asyncio.to_thread(_write_document, d.kind, profile, job, choice, d.use_ai)

    def save():
        label = documents.KINDS[d.kind]
        row = CareerDocument.objects.create(user_id=uid, job_id=job_id, kind=d.kind, source=source,
                                            title=f"{label}: {job['title']} at {job['company']}" if job_id else f"{label}: general",
                                            content=documents.clean_content(d.kind, content))
        return _doc(row, True)
    return await sync_to_async(save)()


def get_document(request, uid, doc_id):
    return _doc(_own(CareerDocument, uid, doc_id, "Document"), True)


def edit_document(request, uid, doc_id):
    d = _own(CareerDocument, uid, doc_id, "Document")
    content = body(request).get("content")
    if not isinstance(content, dict):
        raise ApiError(422, "content must be an object")
    d.content, d.approved_at = documents.clean_content(d.kind, content), None  # an edit always needs a new approval
    d.save()
    return _doc(d, True)


def approve_document(request, uid, doc_id):
    d = _own(CareerDocument, uid, doc_id, "Document")
    text = json.dumps(d.content, ensure_ascii=False)
    if hole := re.search(r"\[(?:Your|Say|your main)[^\]]*\]", text):
        raise ApiError(400, f"Fill in {hole.group(0)} before you approve this")
    d.approved_at = timezone.now()
    d.save()
    tracker.audit(uid, "document_approved", d.title)
    if d.job_id and d.kind == "resume":
        app = Application.objects.filter(user_id=uid, job_id=d.job_id, stage__in=["saved", "shortlisted"]).first()
        if app:
            tracker.set_stage(app, "resume_ready", "Tailored resume approved")
    return _doc(d, True)


def delete_document(request, uid, doc_id):
    _own(CareerDocument, uid, doc_id, "Document").delete()
    return {"status": "deleted"}


def _approved(uid: int, doc_id: int) -> CareerDocument:
    d = _own(CareerDocument, uid, doc_id, "Document")
    if not d.approved_at:
        raise ApiError(409, "Review and approve this document before you download or use it")
    return d


def _style(request) -> str:
    style = request.GET.get("style") or "classic"
    if style not in documents.STYLES:
        raise ApiError(400, "Unknown style")
    return style


def document_styles(request, uid):
    return [{"key": k, "name": v[0], "about": v[1]} for k, v in documents.STYLES.items()]


def preview_document(request, uid, doc_id):
    d = _own(CareerDocument, uid, doc_id, "Document")
    return {"html": documents.to_html(d.kind, d.content, _style(request))}


def _tailored(uid: int, doc_id: int, lock: bool = False) -> tuple[CareerDocument, dict]:
    d = _own(CareerDocument.objects.select_for_update() if lock else CareerDocument, uid, doc_id, "Document")
    if d.kind != "resume":
        raise ApiError(400, "Fixes are for resumes only")
    return d, User.objects.values_list("profile", flat=True).get(pk=uid) or {}


def list_fixes(request, uid, doc_id):
    d, profile = _tailored(uid, doc_id)
    return {"fixes": documents.list_fixes(d.content, profile)}


class FixIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=60)
    confirmed: bool = False


@transaction.atomic
def apply_fixes(request, uid, doc_id):
    f = body(request, FixIn)
    d, profile = _tailored(uid, doc_id, lock=True)
    wanted = [x for x in documents.list_fixes(d.content, profile) if x["id"] in f.ids]
    if not wanted:
        raise ApiError(409, "The resume changed. Look at the list again.")
    if any(x["confirm"] for x in wanted) and not f.confirmed:
        raise ApiError(400, "Confirm that you have really used this skill")
    n = documents.apply_fixes(d.content, profile, f.ids, f.confirmed)
    d.approved_at = None  # like any other edit
    d.save()
    return {"applied": n, "document": _doc(d, True), "fixes": documents.list_fixes(d.content, profile)}


async def _pdf(uid: int, d: CareerDocument, style: str) -> bytes:
    try:
        return await documents.to_pdf(uid, d.kind, d.content, style)
    except Exception as e:  # noqa: BLE001 - usually the browser engine isn't installed
        wf.log.exception("pdf export failed")
        raise ApiError(503, "Could not make the PDF. The browser engine may still be installing. Try the Word file instead.") from e


def _filename(d: CareerDocument) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", d.title).strip("-")[:70] or "document"


async def export_document(request, uid, doc_id):
    fmt = request.GET.get("format", "pdf")
    if fmt not in ("pdf", "docx"):
        raise ApiError(400, "Format must be pdf or docx")
    style = _style(request)
    d = await sync_to_async(_approved)(uid, doc_id)
    if fmt == "pdf":
        data, kind = await _pdf(uid, d, style), "application/pdf"
    else:
        data = await asyncio.to_thread(documents.to_docx, d.kind, d.content, style)
        kind = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return HttpResponse(data, content_type=kind,
                        headers={"Content-Disposition": f'attachment; filename="{_filename(d)}.{fmt}"'})


async def attach_document(request, uid, doc_id):
    """Save the approved PDF among the user's resumes, so an application can use it."""
    style = _style(request)
    d = await sync_to_async(_approved)(uid, doc_id)
    folder = resume_dir(uid)
    dest = folder / f"{_filename(d)}-{d.id}.pdf"
    if not dest.exists() and folder.exists() and sum(1 for _ in folder.glob("*")) >= MAX_RESUMES:
        raise ApiError(400, f"You can keep up to {MAX_RESUMES} resume files")
    data = await _pdf(uid, d, style)
    folder.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return {"path": str(dest), "name": dest.name}


# -------------------------------------------------------- assistant
class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    match_ids: list[int] = Field([], max_length=4)


async def ask(request, uid):
    d = body(request, Ask)
    db = sync_to_async
    ruled = await db(assistant.by_rules)(uid, d.question, d.match_ids)
    if ruled:
        return {"mode": "rules", "model": None, "sources": [], "warning": None, **ruled}
    pending = await db(rag.sync_index)(uid)
    model = await asyncio.to_thread(ai.embed_model)
    batch = pending[:rag.EMBED_BATCH]  # the rest are picked up by the next questions; word search covers them meanwhile
    vectors = await asyncio.to_thread(ai.embed, [t for _, t in batch], budget=20) if model and batch else None
    if vectors:
        await db(rag.store_embeddings)(uid, [i for i, _ in batch], vectors, model)
    q_vec = await asyncio.to_thread(ai.embed, [d.question], query=True, budget=10) if model else None
    found = await db(assistant.passages)(uid, d.question, d.match_ids, q_vec[0] if q_vec else None, model)
    choice = (await db(user_settings)(uid)).get("ai", "auto")
    out = await asyncio.to_thread(lambda: assistant.from_passages(d.question, found, ai.resolve(choice)))
    refs = [int(p["ref"]) for p in found if p["kind"] == "job"] if d.match_ids else []

    def cards():
        return [serialize_match(m) for m in JobMatch.objects.filter(user_id=uid, id__in=refs).select_related("job")[:3]]
    return {**out, "jobs": await db(cards)() if refs else []}


# -------------------------------------------------------- knowledge
class Note(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=200_000)
    category: str = Field("notes", max_length=40)
    tags: list[str] = Field([], max_length=12)
    source_url: str = Field("", max_length=2000)
    published_on: date | None = None


def _knowledge(d: KnowledgeDocument, full: bool = False) -> dict:
    return {"id": d.id, "title": d.title, "category": d.category, "tags": d.tags, "source_url": d.source_url,
            "published_on": d.published_on, "created_at": d.created_at, "size": len(d.text)} | ({"text": d.text} if full else {})


def list_knowledge(request, uid):
    q, cat = request.GET.get("q", "").strip().lower(), request.GET.get("category", "").strip().lower()
    hit = lambda *parts: all(w in " ".join(parts).lower() for w in q.split())
    docs = [d for d in KnowledgeDocument.objects.filter(user_id=uid).order_by("-id")
            if hit(d.title, d.text, *d.tags) and (not cat or d.category.lower() == cat)]
    return {"documents": [_knowledge(d) for d in docs],
            "guides": [g for g in GUIDES if hit(g["title"], g["text"]) and (not cat or g["category"].lower() == cat)]}


def add_knowledge(request, uid):
    if KnowledgeDocument.objects.filter(user_id=uid).count() >= MAX_DOCUMENTS:
        raise ApiError(400, f"You can keep up to {MAX_DOCUMENTS} documents. Delete some first.")
    if (request.content_type or "").startswith("multipart/"):
        note = _uploaded_note(request, uid)
    else:
        note = body(request, Note)
    if note.source_url and not safe_url(note.source_url):
        raise ApiError(400, "The source link must start with http:// or https://")
    d = KnowledgeDocument.objects.create(user_id=uid, title=note.title.strip(), text=note.text.replace("\x00", ""), category=note.category.strip() or "notes",
                                         tags=[t.strip()[:40] for t in note.tags if t.strip()], source_url=note.source_url, published_on=note.published_on)
    return _knowledge(d, True)


def _uploaded_note(request, uid) -> Note:
    file = request.FILES.get("file")
    if file is None:
        raise ApiError(422, "No file was uploaded")
    name = Path((file.name or "").replace("\\", "/")).name
    ext = Path(name).suffix.lower()
    data = file.read(MAX_BYTES + 1)
    if ext not in (".pdf", ".docx", ".md", ".txt"):
        raise ApiError(400, "Upload a PDF, Word (.docx), Markdown or text file")
    if len(data) > MAX_BYTES or (ext in (".pdf", ".docx") and not _looks_like(ext, data)):
        raise ApiError(400, "That file is too large or isn't what its name says")
    if ext in (".md", ".txt"):
        text = data.decode("utf-8", "replace")
    else:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / f"upload{ext}"
            f.write_bytes(data)
            try:
                text = extract_text(f)
            except ResumeError as e:
                raise ApiError(400, str(e)) from e
    get = request.POST.get
    try:
        return Note(title=(get("title") or Path(name).stem)[:200], text=text[:200_000], category=(get("category") or "notes"),
                    tags=[t for t in (get("tags") or "").split(",") if t.strip()], source_url=get("source_url") or "",
                    published_on=get("published_on") or None)
    except ValueError as e:
        raise ApiError(400, "The file has no readable text, or a detail is not valid") from e


def get_knowledge(request, uid, doc_id):
    return _knowledge(_own(KnowledgeDocument, uid, doc_id, "Document"), True)


def delete_knowledge(request, uid, doc_id):
    _own(KnowledgeDocument, uid, doc_id, "Document").delete()
    return {"status": "deleted"}


# --------------------------------------------------------- settings
async def get_ai(request, uid):
    choice = (await sync_to_async(user_settings)(uid)).get("ai", "auto")
    return await asyncio.to_thread(ai.status, choice, True)


class AiChoice(BaseModel):
    choice: Literal["auto", "off", "ollama", "gemini", "openai", "anthropic"]


async def set_ai(request, uid):
    choice = body(request, AiChoice).choice
    await sync_to_async(save_setting)(uid, "ai", choice)
    await sync_to_async(tracker.audit)(uid, "ai_provider_changed", choice)
    return await asyncio.to_thread(ai.status, choice, True)


async def test_ai(request, uid):
    choice = (await sync_to_async(user_settings)(uid)).get("ai", "auto")

    def run():
        p = ai.resolve(choice)
        if not p:
            return {"ok": False, "detail": "No AI model is available. JobPilot keeps working without one.", "ms": None}
        start = datetime.now()
        try:
            ai.chat(p, "Reply with one word.", "Say ready.", max_tokens=200)
        except ai.AIUnavailable as e:
            return {"ok": False, "detail": str(e), "ms": None}
        return {"ok": True, "detail": f"{p.model} answered", "ms": int((datetime.now() - start).total_seconds() * 1000)}
    return await asyncio.to_thread(run)


def get_weights(request, uid):
    return {**WEIGHTS, **(user_settings(uid).get("weights") or {})}


def set_weights(request, uid):
    weights = clean_weights(body(request))
    save_setting(uid, "weights", weights)
    return weights


def list_audit(request, uid):
    return list(AuditLog.objects.filter(user_id=uid).order_by("-id")[:100].values("action", "detail", "created_at"))


# ---------------------------------------------------------- OpenAPI
def openapi(request):
    """Built from the routes themselves, so it can't list an endpoint that doesn't exist."""
    from ..urls import urlpatterns as routes
    paths: dict = {}
    for r in routes:
        handlers = getattr(r.callback, "handlers", None)
        if not handlers:
            continue
        url = "/" + re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", str(r.pattern))
        params = [{"name": n, "in": "path", "required": True, "schema": {"type": "integer" if k == "int" else "string"}}
                  for k, n in re.findall(r"<(?:(\w+):)?(\w+)>", str(r.pattern))]
        paths[url] = {m.lower(): {
            "operationId": f"{h.__name__}_{m.lower()}", "summary": (h.__doc__ or h.__name__.replace("_", " ").capitalize()).strip().split("\n")[0],
            "parameters": params, "security": [] if r.callback.public else [{"bearer": []}],
            "responses": {"200": {"description": "OK"}, "400": {"description": "The request can't be carried out"}} |
                         ({} if r.callback.public else {"401": {"description": "Sign in first"}})} for m, h in handlers.items()}
    return JsonResponse({"openapi": "3.1.0", "info": {"title": "JobPilot API", "version": "2.0.0"}, "paths": paths,
                         "components": {"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}}})


urlpatterns = [
    path("job-categories", route(public=True, GET=job_categories)),
    path("me/jobs/compare", route(GET=compare_jobs)),
    path("me/jobs/<int:match_id>", route(GET=job_detail)),
    path("me/skill-gap", route(GET=skill_gap)),
    path("me/tracker", route(GET=list_tracker, POST=add_to_tracker)),
    path("me/tracker/export.csv", route(GET=tracker_csv)),
    path("me/tracker/<int:app_id>", route(PATCH=edit_tracked)),
    path("me/tracker/<int:app_id>/history", route(GET=tracker_history)),
    path("me/documents", route(GET=list_documents, POST=create_document)),
    path("me/documents/styles", route(GET=document_styles)),
    path("me/documents/<int:doc_id>/fixes", route(GET=list_fixes, POST=apply_fixes)),
    path("me/documents/<int:doc_id>/preview", route(GET=preview_document)),
    path("me/documents/<int:doc_id>", route(GET=get_document, PUT=edit_document, DELETE=delete_document)),
    path("me/documents/<int:doc_id>/approve", route(POST=approve_document)),
    path("me/documents/<int:doc_id>/export", route(GET=export_document)),
    path("me/documents/<int:doc_id>/attach", route(POST=attach_document)),
    path("me/assistant", route(POST=ask)),
    path("me/knowledge", route(GET=list_knowledge, POST=add_knowledge)),
    path("me/knowledge/<int:doc_id>", route(GET=get_knowledge, DELETE=delete_knowledge)),
    path("me/ai", route(GET=get_ai, PUT=set_ai)),
    path("me/ai/test", route(POST=test_ai)),
    path("me/match-weights", route(GET=get_weights, PUT=set_weights)),
    path("me/audit", route(GET=list_audit)),
    path("openapi.json", openapi),
]
