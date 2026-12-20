"""Signed bearer tokens and protection against password guessing."""
from __future__ import annotations

import time

from django.core import signing

TOKEN_TTL = 7 * 24 * 3600
_SALT = "jobpilot.auth"


def make_token(user_id: int) -> str:
    return signing.dumps({"uid": user_id}, salt=_SALT)


def read_token(token: str) -> int | None:
    try:
        return int(signing.loads(token, salt=_SALT, max_age=TOKEN_TTL)["uid"])
    except (signing.BadSignature, ValueError, KeyError, TypeError):
        return None


class LoginThrottle:
    """Slow down password guessing: max 5 failures per email per 15 minutes."""

    def __init__(self, limit=5, window=900):
        self.limit, self.window, self.fails = limit, window, {}

    def blocked(self, key: str) -> bool:
        now = time.time()
        self.fails[key] = [t for t in self.fails.get(key, []) if now - t < self.window]
        return len(self.fails[key]) >= self.limit

    def fail(self, key: str):
        self.fails.setdefault(key, []).append(time.time())

    def reset(self, key: str):
        self.fails.pop(key, None)


throttle = LoginThrottle()
