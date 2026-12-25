"""Encryption helpers. Passwords and OTPs are never persisted; only encrypted
browser session state (cookies/localStorage) is stored, isolated per user+platform."""
import json
import re

from cryptography.fernet import Fernet, InvalidToken

from .config import settings

_SECRET_PATTERNS = [
    re.compile(r"(?i)(password|passwd|otp|token|cookie|authorization|secret)(\"?\s*[:=]\s*)(\"[^\"]*\"|\S+)"),
]


def _fernet(key: str | None = None) -> Fernet:
    key = key or settings.encryption_key
    if not key:
        raise RuntimeError("JOBAGENT_ENCRYPTION_KEY is not set (generate with `python -m jobagent.security`)")
    return Fernet(key.encode())


def encrypt_json(obj, key: str | None = None) -> bytes:
    return _fernet(key).encrypt(json.dumps(obj).encode())


def decrypt_json(blob: bytes, key: str | None = None):
    try:
        return json.loads(_fernet(key).decrypt(blob))
    except InvalidToken as e:
        raise ValueError("Session data could not be decrypted") from e


def redact(text: str) -> str:
    """Strip secrets before anything is written to ordinary logs."""
    for p in _SECRET_PATTERNS:
        text = p.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", text)
    return text


if __name__ == "__main__":
    print(Fernet.generate_key().decode())


# ------------------------------------------------------------------ passwords
import hmac  # noqa: E402
import ipaddress  # noqa: E402
import logging  # noqa: E402
import os  # noqa: E402
import socket  # noqa: E402
import time  # noqa: E402
import uuid  # noqa: E402
from urllib.parse import urlsplit  # noqa: E402

from django.http import HttpResponse  # noqa: E402
from django.utils.decorators import sync_and_async_middleware  # noqa: E402

_COMMON_PASSWORDS = frozenset("""password password1 password12 password123 passw0rd p@ssw0rd 12345678 123456789
1234567890 qwertyui qwerty123 qwertyuiop 11111111 1q2w3e4r abc12345 iloveyou1 letmein1 welcome1 welcome123
admin123 administrator changeme monkey123 dragon123 football1 baseball1 master123 sunshine1 princess1
00000000 987654321 qazwsx123 jobpilot jobpilot1 jobpilot123""".split())


def password_problem(password: str, email: str = "") -> str | None:
    """Return a user-facing reason the password is too weak, or None if acceptable."""
    if len(password) < 8:
        return "Password must be at least 8 characters"
    if len(password) > 128:
        return "Password must be at most 128 characters"
    low = password.lower()
    if low in _COMMON_PASSWORDS or len(set(password)) < 4:
        return "That password is too common. Choose something harder to guess"
    if password.isdigit():
        return "Password can't be only numbers"
    local = email.split("@")[0].lower()
    if len(local) >= 4 and local in low and len(password) < len(local) + 4:
        return "Password is too similar to your email address"
    return None


def safe_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


# ------------------------------------------------------------------ SSRF guard
_BLOCKED_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home", ".corp", ".intranet")


def _ip_is_public(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a.is_global and not a.is_multicast


def is_public_url(url: str | None, resolve: bool | None = None) -> bool:
    """True only for http(s) links to public hosts. Blocks localhost, private/link-local/metadata
    addresses and credentials in the URL, so server-side browsing can't be aimed at internal services.
    With resolve (default from JOBAGENT_RESOLVE_DNS=1) the hostname's addresses are checked too."""
    try:
        p = urlsplit((url or "").strip())
        host, _ = p.hostname, p.port
    except ValueError:
        return False
    if p.scheme not in ("http", "https") or not host or p.username or p.password:
        return False
    host = host.rstrip(".").lower()
    if host == "localhost" or host.endswith(_BLOCKED_SUFFIXES) or ("." not in host and ":" not in host):
        return False
    try:
        ipaddress.ip_address(host)
        return _ip_is_public(host)
    except ValueError:
        pass
    if host.isdigit() or host.startswith("0x"):  # 2130706433 / 0x7f000001 style addresses
        return False
    if resolve is None:
        resolve = os.getenv("JOBAGENT_RESOLVE_DNS") == "1"
    if resolve:
        try:
            infos = socket.getaddrinfo(host, None)
        except OSError:
            return True  # unresolvable: the browser will simply fail
        return all(_ip_is_public(i[4][0]) for i in infos)
    return True


# ------------------------------------------------------------------ logging
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"), "level": record.levelname,
               "logger": record.name, "msg": redact(record.getMessage())}
        for k in ("request_id", "method", "path", "status", "ms", "ip", "user"):
            if hasattr(record, k):
                out[k] = getattr(record, k)
        if record.exc_info:
            out["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(out, default=str)


def logging_config(debug: bool) -> dict:
    level = os.getenv("JOBAGENT_LOG_LEVEL", "DEBUG" if debug else "INFO").upper()
    fmt = "json" if os.getenv("JOBAGENT_LOG_JSON", "0" if debug else "1") == "1" else "plain"
    return {"version": 1, "disable_existing_loggers": False,
            "formatters": {"json": {"()": "jobagent.security.JsonFormatter"},
                           "plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
            "handlers": {"console": {"class": "logging.StreamHandler", "formatter": fmt}},
            "loggers": {"jobagent": {"handlers": ["console"], "level": level, "propagate": False},
                        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False}}}


def client_ip(request) -> str:
    """Caller address. X-Forwarded-For is honoured only behind a proxy you trust (JOBAGENT_TRUST_PROXY=1);
    the right-most entry is the one our own proxy appended, so it can't be spoofed by the client."""
    if os.getenv("JOBAGENT_TRUST_PROXY") == "1":
        fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if fwd:
            return fwd.split(",")[-1].strip()[:64]
    return request.META.get("REMOTE_ADDR", "") or "unknown"


# ------------------------------------------------------------------ middleware
_access_log = logging.getLogger("jobagent.access")
_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'",
}


def _cors_origins() -> set[str]:
    return {o.strip().rstrip("/") for o in os.getenv("JOBAGENT_CORS_ORIGINS", "").split(",") if o.strip()}


def _request_id(request) -> str:
    rid = re.sub(r"[^A-Za-z0-9_\-]", "", request.headers.get("X-Request-ID", ""))[:64]
    return rid or uuid.uuid4().hex[:16]


def _finish(request, response, rid: str, started: float):
    for k, v in _HEADERS.items():
        response.headers.setdefault(k, v)
    if not request.path.startswith(("/fonts/", "/icon.svg")):
        response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Request-ID"] = rid
    if request.is_secure() or request.META.get("HTTP_X_FORWARDED_PROTO") == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    origin = request.headers.get("Origin", "").rstrip("/")
    if origin and origin in _cors_origins():
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
    if request.path != "/healthz":
        _access_log.info("request", extra={"request_id": rid, "method": request.method, "path": request.path,
                                           "status": response.status_code, "ip": client_ip(request),
                                           "ms": round((time.monotonic() - started) * 1000)})
    return response


def _preflight(request):
    origin = request.headers.get("Origin", "").rstrip("/")
    if request.method == "OPTIONS" and origin and origin in _cors_origins():
        r = HttpResponse(status=204)
        r.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        r.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        r.headers["Access-Control-Max-Age"] = "600"
        return r
    return None


@sync_and_async_middleware
def hardening_middleware(get_response):
    """Security headers, optional CORS allow-list, request ids and structured access log."""
    import asyncio
    if asyncio.iscoroutinefunction(get_response):
        async def amw(request):
            rid, t = _request_id(request), time.monotonic()
            return _finish(request, _preflight(request) or await get_response(request), rid, t)
        return amw

    def mw(request):
        rid, t = _request_id(request), time.monotonic()
        return _finish(request, _preflight(request) or get_response(request), rid, t)
    return mw
