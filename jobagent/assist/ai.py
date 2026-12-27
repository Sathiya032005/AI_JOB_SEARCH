"""One place for every language model call. Nothing in JobPilot needs a model: each feature has a
rule-based path, and a model only improves it.

Order for "auto": the AI_PROVIDER set by whoever runs the server, else a local Ollama if it is
running. A cloud provider is used only when its key is set AND it was chosen (by AI_PROVIDER or by
the user), because it sends resume text to that company.

These functions block, so async views call them with asyncio.to_thread."""
from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
from dataclasses import dataclass
from operator import mul

import httpx

log = logging.getLogger("jobagent.ai")

CHOICES = ("auto", "off", "ollama", "gemini", "openai", "anthropic")
CHAT_TIMEOUT = 90
_CHAT_PREFERENCE = ("llama3", "qwen3", "qwen2.5", "gemma", "mistral", "phi", "lfm")
_EMBED_PREFERENCE = ("bge-m3", "nomic-embed-text", "mxbai-embed", "all-minilm")
_NOT_CHAT = re.compile(r"embed|bge|minilm|coder|vision|ocr", re.I)
_local_slots = threading.BoundedSemaphore(1)  # a home computer runs one local answer at a time
_tags_cache: tuple[float, str, list[dict] | None] = (0.0, "", None)


class AIUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Provider:
    name: str
    model: str
    local: bool


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


def _keep_alive() -> str:
    """How long Ollama keeps a model in memory after an answer. A 3B model holds 3-4 GB, half of a small computer."""
    return _env("OLLAMA_KEEP_ALIVE", "2m")


def _ollama_url() -> str:
    return _env("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")


def ollama_models(refresh: bool = False) -> list[dict] | None:
    """Installed models, or None when Ollama isn't running. Never downloads anything."""
    global _tags_cache
    url = _ollama_url()
    at, cached_url, models = _tags_cache
    if not refresh and cached_url == url and time.time() - at < 30:
        return models
    try:
        r = httpx.get(f"{url}/api/tags", timeout=2)
        r.raise_for_status()
        models = [{"name": m["name"], "size_gb": round((m.get("size") or 0) / 1e9, 1),
                   "embedding": bool(re.search(r"embed|bge|minilm", m["name"], re.I))}
                  for m in r.json().get("models", []) if m.get("name")]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        models = None
    _tags_cache = (time.time(), url, models)
    return models


def _pick(models: list[dict] | None, wanted: str, preference: tuple, usable) -> str | None:
    names = [m["name"] for m in models or []]
    if wanted:
        return next((n for n in names if n == wanted or n.split(":")[0] == wanted), None)
    names = [n for n in names if usable(n)]
    return next((n for p in preference for n in names if n.startswith(p)), None)


def ollama_chat_model() -> str | None:
    return _pick(ollama_models(), _env("OLLAMA_CHAT_MODEL"), _CHAT_PREFERENCE, lambda n: not _NOT_CHAT.search(n))


def embed_model() -> str | None:
    if _env("AI_PROVIDER") == "off":
        return None
    return _pick(ollama_models(), _env("OLLAMA_EMBEDDING_MODEL"), _EMBED_PREFERENCE, lambda n: True)


_CLOUD = {"gemini": ("GEMINI_API_KEY", "GEMINI_MODEL", "gemini-2.5-flash"),
          "openai": ("OPENAI_API_KEY", "OPENAI_MODEL", "gpt-4o-mini"),
          "anthropic": ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "claude-sonnet-5-5")}


def _provider(name: str) -> Provider | None:
    if name == "ollama":
        model = ollama_chat_model()
        return Provider("ollama", model, True) if model else None
    if name in _CLOUD:
        key, model_var, default = _CLOUD[name]
        return Provider(name, _env(model_var, default), False) if _env(key) else None
    return None


def resolve(choice: str = "auto") -> Provider | None:
    server = _env("AI_PROVIDER", "auto").lower()
    if choice == "off" or server == "off":
        return None
    if choice in ("", "auto", None):
        choice = server if server in CHOICES and server != "auto" else "ollama"
    return _provider(choice)


def status(choice: str = "auto", refresh: bool = False) -> dict:
    """What the AI settings screen shows. Reports whether keys exist, never the keys."""
    models = ollama_models(refresh)
    active = resolve(choice)
    chat = ollama_chat_model()
    rows = [{"name": "ollama", "label": "Ollama (on this computer)", "local": True, "ready": bool(chat),
             "model": chat, "detail": "Not running" if models is None else
             "No chat model installed. Run: ollama pull llama3.2:3b" if not chat else "Ready"}]
    for name, label in (("gemini", "Google Gemini"), ("openai", "OpenAI or compatible"), ("anthropic", "Anthropic Claude")):
        p = _provider(name)
        rows.append({"name": name, "label": label, "local": False, "ready": bool(p), "model": p.model if p else None,
                     "detail": "Ready. Sends your resume text to this company." if p else f"Needs {_CLOUD[name][0]} in .env"})
    return {"choice": choice, "active": {"name": active.name, "model": active.model, "local": active.local} if active else None,
            "disabled_by_server": _env("AI_PROVIDER") == "off", "providers": rows,
            "installed": models or [], "embedding_model": embed_model(),
            "requirements": "Rough guide: a 1-3B model needs about 4 GB of free memory, a 7-8B model about 8 GB."}


# ------------------------------------------------------------------ chat
def chat(p: Provider, system: str, user: str, *, schema: dict | None = None, max_tokens: int = 700) -> str:
    try:
        if p.name == "ollama":
            if not _local_slots.acquire(timeout=30):
                raise AIUnavailable("The local model is busy")
            try:
                body = {"model": p.model, "stream": False, "keep_alive": _keep_alive(), "options": {"temperature": 0.2, "num_predict": max_tokens,
                                                                      "num_ctx": 6144},
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
                if schema:
                    body["format"] = schema
                r = httpx.post(f"{_ollama_url()}/api/chat", json=body, timeout=CHAT_TIMEOUT)
                r.raise_for_status()
                text = r.json()["message"]["content"]
            finally:
                _local_slots.release()
        elif p.name == "gemini":
            cfg = {"temperature": 0.2, "maxOutputTokens": max_tokens * 3}
            if schema:
                cfg["responseMimeType"] = "application/json"
            r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{p.model}:generateContent",
                           headers={"x-goog-api-key": _env("GEMINI_API_KEY")}, timeout=CHAT_TIMEOUT,
                           json={"systemInstruction": {"parts": [{"text": system}]}, "generationConfig": cfg,
                                 "contents": [{"role": "user", "parts": [{"text": user}]}]})
            r.raise_for_status()
            text = "".join(x.get("text", "") for x in r.json()["candidates"][0]["content"]["parts"])
        elif p.name == "openai":
            body = {"model": p.model, "temperature": 0.2, "max_tokens": max_tokens,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            if schema:
                body["response_format"] = {"type": "json_object"}
            r = httpx.post(_env("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions",
                           headers={"Authorization": f"Bearer {_env('OPENAI_API_KEY')}"}, json=body, timeout=CHAT_TIMEOUT)
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"]
        else:
            r = httpx.post("https://api.anthropic.com/v1/messages", timeout=CHAT_TIMEOUT,
                           headers={"x-api-key": _env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"},
                           json={"model": p.model, "max_tokens": max_tokens, "system": system,
                                 "messages": [{"role": "user", "content": user}]})
            r.raise_for_status()
            text = "".join(b.get("text", "") for b in r.json()["content"])
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as e:
        # Type only: messages and URLs can hold resume text or keys.
        log.warning("AI provider %s failed: %s", p.name, type(e).__name__)
        raise AIUnavailable(f"{p.name} did not answer") from None
    text = re.sub(r"(?s)<think>.*?</think>", "", text or "").strip()
    if not text:
        raise AIUnavailable(f"{p.name} sent an empty answer")
    return text


def chat_json(p: Provider, system: str, user: str, schema: dict, max_tokens: int = 700) -> dict:
    """A JSON object that has every required key, or AIUnavailable."""
    text = chat(p, f"{system}\nAnswer with one JSON object only, matching this schema: {json.dumps(schema)}", user,
                schema=schema, max_tokens=max_tokens)
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group(0)) if m else None
    except ValueError:
        data = None
    if not isinstance(data, dict) or any(k not in data for k in schema.get("required", [])):
        raise AIUnavailable("The model did not return usable JSON")
    return data


# ------------------------------------------------------------ embeddings
def embed(texts: list[str], *, query: bool = False, budget: float = CHAT_TIMEOUT) -> list[list[float]] | None:
    """Vectors from the local embedding model only, so indexing never sends data out.
    None if there isn't one, or if it needs more than `budget` seconds (the first call also loads the model)."""
    model = embed_model()
    if not model or not texts:
        return None
    if model.startswith("nomic"):
        texts = [("search_query: " if query else "search_document: ") + t for t in texts]
    out, end = [], time.monotonic() + budget
    try:
        for i in range(0, len(texts), 32):
            left = end - time.monotonic()
            if left <= 0:
                raise httpx.ReadTimeout("embedding budget used up")
            r = httpx.post(f"{_ollama_url()}/api/embed", timeout=left,
                           json={"model": model, "input": [t[:4000] for t in texts[i:i + 32]], "truncate": True, "keep_alive": _keep_alive()})
            r.raise_for_status()
            out += r.json()["embeddings"]
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
        log.warning("embedding failed: %s", type(e).__name__)
        return None
    return [[round(x, 5) for x in v] for v in out] if len(out) == len(texts) else None


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    na, nb = math.sqrt(sum(map(mul, a, a))), math.sqrt(sum(map(mul, b, b)))
    return sum(map(mul, a, b)) / (na * nb) if na and nb else 0.0
