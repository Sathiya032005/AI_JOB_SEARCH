"""Browser session management: one isolated BrowserContext per (user, platform),
encrypted storage_state persistence, OTP pause/resume, crash recovery."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from asgiref.sync import sync_to_async
from django.utils import timezone

from ..config import settings
from ..models import UserConsentRecord, UserPlatformSession
from ..security import decrypt_json, encrypt_json, redact

log = logging.getLogger("jobagent.sessions")


class HumanInputBroker:
    """Pauses automation until the user supplies input (OTP, manual CAPTCHA, etc.).
    The API layer resolves requests; values are never persisted or logged."""

    def __init__(self):
        self._waiting: dict[tuple[int, str], asyncio.Future] = {}
        self.notifications: dict[int, list[dict]] = {}

    def notify(self, user_id: int, kind: str, message: str, **extra):
        self.notifications.setdefault(user_id, []).append({"kind": kind, "message": message, **extra})

    async def request(self, user_id: int, key: str, message: str, timeout: int | None = None) -> str:
        fut = asyncio.get_running_loop().create_future()
        self._waiting[(user_id, key)] = fut
        self.notify(user_id, "input_required", message, key=key)
        try:
            return await asyncio.wait_for(fut, timeout or settings.otp_wait_seconds)
        finally:
            self._waiting.pop((user_id, key), None)

    def pending(self, user_id: int) -> list[str]:
        return [k for (u, k) in self._waiting if u == user_id]

    def resolve(self, user_id: int, key: str, value: str) -> bool:
        fut = self._waiting.get((user_id, key))
        if fut and not fut.done():
            fut.set_result(value)
            return True
        return False


broker = HumanInputBroker()


class BrowserManager:
    def __init__(self):
        self._pw = None
        self._browser = None
        self._sem = None
        self._loop = None

    def _bind_loop(self):
        loop = asyncio.get_running_loop()
        if loop is not self._loop:  # new event loop: old Playwright handles are unusable
            self._loop, self._pw, self._browser = loop, None, None
            self._sem = asyncio.Semaphore(settings.max_concurrent_browsers)

    async def _ensure_browser(self):
        if self._browser is None or not self._browser.is_connected():  # crash recovery
            from playwright.async_api import async_playwright
            if self._pw is None:
                self._pw = await async_playwright().start()
            self._browser = await self._pw.chromium.launch(headless=settings.headless)
        return self._browser

    async def open_context(self, user_id: int, platform: str):
        """Fresh isolated context, seeded only with this user's own session for this platform."""
        self._bind_loop()
        await self._sem.acquire()
        try:
            browser = await self._ensure_browser()
            state = await sync_to_async(load_session_state)(user_id, platform)
            ctx = await browser.new_context(storage_state=state)
            ctx.set_default_timeout(settings.navigation_timeout_ms)
            ctx.on("close", lambda *_: self._sem.release())
            return ctx
        except Exception:
            self._sem.release()
            raise

    async def close(self):
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()


def _consented(user_id: int, platform: str) -> bool:
    rec = UserConsentRecord.objects.filter(user_id=user_id, consent_type="store_session",
                                           scope=platform).order_by("-id").first()
    return bool(rec and rec.granted)


def _session(user_id: int, platform: str):
    return UserPlatformSession.objects.filter(user_id=user_id, platform=platform)


def load_session_state(user_id: int, platform: str) -> dict | None:
    row = _session(user_id, platform).first()
    if not row or not row.encrypted_state or row.status != "active":
        return None
    if row.expires_at and row.expires_at < timezone.now():
        row.status = "expired"
        row.save(update_fields=["status"])
        broker.notify(user_id, "session_expired", f"Your {platform} session expired. Please re-authenticate.",
                      platform=platform)
        return None
    return decrypt_json(bytes(row.encrypted_state))


async def save_session_state(user_id: int, platform: str, ctx) -> bool:
    """Persist cookies only if the user consented. Returns whether it was stored."""
    if not await sync_to_async(_consented)(user_id, platform):
        return False
    state = await ctx.storage_state()
    now = timezone.now()
    await UserPlatformSession.objects.aupdate_or_create(
        user_id=user_id, platform=platform,
        defaults={"encrypted_state": encrypt_json(state), "status": "active", "last_verified_at": now,
                  "expires_at": now + timedelta(hours=settings.session_ttl_hours)})
    log.info(redact(f"session stored user={user_id} platform={platform}"))
    return True


def delete_session(user_id: int, platform: str) -> None:
    _session(user_id, platform).delete()


def mark_expired(user_id: int, platform: str) -> None:
    _session(user_id, platform).update(status="expired")
    broker.notify(user_id, "session_expired", f"Your {platform} session is no longer valid. Please re-authenticate.",
                  platform=platform)


browsers = BrowserManager()
