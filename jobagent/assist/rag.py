"""Search over one user's own data: profile, matched jobs, uploaded documents, plus the built-in guides.

Hybrid: BM25 word search always, and embedding similarity too when a local embedding model exists.
The two rankings are merged by reciprocal rank. Every query is filtered by user_id."""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter

from ..jobs.matching import tokens
from ..models import JobMatch, KnowledgeChunk, KnowledgeDocument, User
from .guides import GUIDES

CHUNK = 900
OVERLAP = 120
MAX_JOBS = 200
EMBED_BATCH = 48


def split_text(text: str, size: int = CHUNK, overlap: int = OVERLAP) -> list[str]:
    """Pieces of about `size` characters that end at a paragraph, line or sentence when possible."""
    text = re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", (text or "").strip()))
    out, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            window = text[start + size // 2:end]
            cut = max(window.rfind("\n"), window.rfind(". ") + 1)
            if cut > 0:
                end = start + size // 2 + cut
        piece = text[start:end].strip()
        if piece:
            out.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return out


def _wanted(uid: int) -> dict[tuple, dict]:
    want: dict[tuple, dict] = {}

    def add(kind, ref, title, text, url="", limit=40):
        for i, piece in enumerate(split_text(text)[:limit]):
            want[(kind, str(ref), i)] = {"title": title, "url": url, "text": piece,
                                         "sha": hashlib.sha256(f"{title}\n{url}\n{piece}".encode()).hexdigest()}

    p = User.objects.get(pk=uid).profile or {}
    lists = lambda v: ", ".join(map(str, v)) if isinstance(v, list) else str(v or "")
    about = "\n".join(f"{label}: {lists(p[k])}" for k, label in (
        ("job_titles", "Job titles"), ("years_experience", "Years of experience"), ("education_summary", "Education"),
        ("skills", "Skills"), ("certifications", "Certifications"), ("location", "Location")) if p.get(k))
    add("profile", "about", "Your profile", about)
    add("profile", "experience", "Your work experience", str(p.get("experience") or ""))
    add("profile", "projects", "Your projects", str(p.get("projects") or ""))
    for m in JobMatch.objects.filter(user_id=uid).exclude(status="hidden").select_related("job").order_by("-score")[:MAX_JOBS]:
        j, raw = m.job, m.job.raw or {}
        head = " ".join(f"{label}{v}." for label, v in (("", f"{j.title} at {j.company}"), ("Location: ", j.location), ("Pay: ", raw.get("salary"))) if v)
        add("job", m.id, f"{j.title} at {j.company}", f"{head}\n{raw.get('description') or ''}", raw.get("url") or j.url, limit=3)
    for d in KnowledgeDocument.objects.filter(user_id=uid):
        add("document", d.id, d.title, d.text, d.source_url)
    return want


def sync_index(uid: int) -> list[tuple[int, str]]:
    """Bring the stored chunks in line with the user's data. Returns chunks that have no embedding yet."""
    want = _wanted(uid)
    have = {(c.kind, c.ref, c.position): c for c in KnowledgeChunk.objects.filter(user_id=uid).defer("embedding")}
    gone = [c.id for k, c in have.items() if k not in want or want[k]["sha"] != c.sha]
    if gone:
        KnowledgeChunk.objects.filter(user_id=uid, id__in=gone).delete()
    new = [KnowledgeChunk(user_id=uid, kind=k[0], ref=k[1], position=k[2], **v) for k, v in want.items()
           if k not in have or have[k].sha != v["sha"]]
    KnowledgeChunk.objects.bulk_create(new, ignore_conflicts=True)
    order = {"profile": 0, "document": 1, "job": 2}
    rows = list(KnowledgeChunk.objects.filter(user_id=uid, embedding__isnull=True).values_list("id", "text", "kind"))
    return [(i, t) for i, t, k in sorted(rows, key=lambda r: (order.get(r[2], 3), r[0]))]


def store_embeddings(uid: int, ids: list[int], vectors: list[list[float]], model: str) -> None:
    rows = [KnowledgeChunk(id=i, embedding=v, embed_model=model) for i, v in zip(ids, vectors)]
    alive = set(KnowledgeChunk.objects.filter(user_id=uid, id__in=ids).values_list("id", flat=True))
    KnowledgeChunk.objects.bulk_update([r for r in rows if r.id in alive], ["embedding", "embed_model"], batch_size=50)


# Words that shape a question but say nothing about its subject.
_ASKING = set("how what why when where which should could would can do does did is are me my please tell explain answer question questions "
              "best good actually need want know".split())


def bm25(query: str, docs: list[str]) -> list[float]:
    q = set(tokens(query))
    bags = [Counter(tokens(d)) for d in docs]
    if not q or not bags:
        return [0.0] * len(docs)
    avg = sum(sum(b.values()) for b in bags) / len(bags) or 1
    df = Counter(w for b in bags for w in q & b.keys())
    out = []
    for b in bags:
        n = sum(b.values())
        out.append(sum(math.log(1 + (len(bags) - df[w] + 0.5) / (df[w] + 0.5)) * b[w] * 2.2 / (b[w] + 1.2 * (0.25 + 0.75 * n / avg))
                       for w in q & b.keys()))
    return out


def retrieve(uid: int, query: str, vector: list[float] | None = None, model: str | None = None, *, k: int = 6,
             kinds: tuple[str, ...] | None = None, jobs: list[int] | None = None) -> list[dict]:
    """The best passages for a question. `jobs` are the matches it is about: they come first and no other job is used."""
    from .ai import cosine
    rows = KnowledgeChunk.objects.filter(user_id=uid)
    if kinds:
        rows = rows.filter(kind__in=kinds)
    items = [{"kind": c.kind, "ref": c.ref, "title": c.title, "url": c.url, "text": c.text,
              "vec": c.embedding if model and c.embed_model == model else None} for c in rows]
    pinned = {str(j) for j in jobs or []}
    if pinned:
        items = [i for i in items if i["kind"] != "job" or i["ref"] in pinned]
    if not kinds or "guide" in kinds:
        items += [{"kind": "guide", "ref": g["id"], "title": g["title"], "url": "", "text": t, "vec": None}
                  for g in GUIDES for t in split_text(g["text"])]
    words = bm25(" ".join(w for w in tokens(query) if w not in _ASKING) or query, [f"{i['title']} {i['text']}" for i in items])
    fused: Counter = Counter()
    for rank, n in enumerate(sorted((n for n, s in enumerate(words) if s > 0.25 * max(words)), key=lambda n: -words[n])[:40]):
        # Guides have no vector. Words decide for them at full weight, or every job advert would outrank them.
        fused[n] += (2 if vector and not items[n]["vec"] else 1) / (60 + rank)
    if vector:
        sims = {n: cosine(vector, i["vec"]) for n, i in enumerate(items) if i["vec"]}
        for rank, n in enumerate(sorted((n for n, s in sims.items() if s > 0.5), key=lambda n: -sims[n])[:40]):
            fused[n] += 1 / (60 + rank)
    for n, i in enumerate(items):
        if pinned and i["kind"] == "job":
            fused[n] += 1
    out, per = [], Counter()
    for n, score in fused.most_common():
        i = items[n]
        if per[(i["kind"], i["ref"])] >= 3:
            continue  # leave room for other sources
        if i["kind"] == "job" and not pinned and per["jobs"] >= k // 2:
            continue  # a general question is not about one advert, and a user has far more adverts than notes
        per["jobs"] += i["kind"] == "job"
        per[(i["kind"], i["ref"])] += 1
        out.append({k_: i[k_] for k_ in ("kind", "ref", "title", "url", "text")} | {"score": round(score, 4)})
        if len(out) == k:
            break
    return out
