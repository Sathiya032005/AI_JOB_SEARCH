"""Signed bearer tokens and protection against password guessing / account spam."""
from __future__ import annotations

import hashlib
import hmac
import os
import threading
import time

from django.conf import settings as dj_settings
from django.core import signing

TOKEN_TTL = int(os.getenv("JOBAGENT_TOKEN_TTL_H", "168")) * 3600
_SALT = "jobpilot.auth"


def password_stamp(password_hash: str) -> str:
    """Short keyed fingerprint of the stored password hash. Tokens carry it, so changing the
    password (or resetting it) instantly invalidates every token issued before."""
    key = dj_settings.SECRET_KEY.encode()
    return hmac.new(key, (password_hash or "").encode(), hashlib.sha256).hexdigest()[:20]


def make_token(user_id: int, password_hash: str = "") -> str:
    return signing.dumps({"uid": user_id, "pv": password_stamp(password_hash)}, salt=_SALT)


def read_token_claims(token: str) -> tuple[int, str] | None:
    try:
        d = signing.loads(token, salt=_SALT, max_age=TOKEN_TTL)
        return int(d["uid"]), str(d.get("pv", ""))
    except (signing.BadSignature, ValueError, KeyError, TypeError, AttributeError):
        return None


def read_token(token: str) -> int | None:
    claims = read_token_claims(token)
    return claims[0] if claims else None


def token_matches(claims_pv: str, password_hash: str) -> bool:
    return bool(claims_pv) and hmac.compare_digest(claims_pv, password_stamp(password_hash))


class RateLimiter:
    """Sliding-window failure counter, safe across threads, bounded in memory."""

    MAX_KEYS = 50_000

    def __init__(self, limit=5, window=900):
        self.limit, self.window, self.fails = limit, window, {}
        self._lock = threading.Lock()

    def _live(self, key: str, now: float) -> list[float]:
        hits = [t for t in self.fails.get(key, []) if now - t < self.window]
        if hits:
            self.fails[key] = hits
        else:
            self.fails.pop(key, None)
        return hits

    def blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._live(key, time.time())) >= self.limit

    def fail(self, key: str):
        now = time.time()
        with self._lock:
            if len(self.fails) > self.MAX_KEYS:  # drop expired keys; never grow without bound
                for k in list(self.fails):
                    self._live(k, now)
                if len(self.fails) > self.MAX_KEYS:
                    self.fails.clear()
            self.fails.setdefault(key, []).append(now)

    def reset(self, key: str):
        with self._lock:
            self.fails.pop(key, None)

    def clear(self):
        with self._lock:
            self.fails.clear()


LoginThrottle = RateLimiter  # backwards compatible name

_LOGIN_LIMIT = int(os.getenv("JOBAGENT_LOGIN_LIMIT", "5"))
throttle = RateLimiter(_LOGIN_LIMIT, 900)                                      # per IP + email
ip_throttle = RateLimiter(int(os.getenv("JOBAGENT_LOGIN_IP_LIMIT", "40")), 900)  # per IP, any email
register_throttle = RateLimiter(int(os.getenv("JOBAGENT_REGISTER_LIMIT", "20")), 3600)  # per IP
password_throttle = RateLimiter(5, 900)                                        # per user, password confirmations


def reset_limiters():
    for t in (throttle, ip_throttle, register_throttle, password_throttle):
        t.clear()
