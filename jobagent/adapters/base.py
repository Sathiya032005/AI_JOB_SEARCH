from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class Mode(str, Enum):
    AUTOMATED = "automated"  # agent fills and (after approval) submits
    ASSISTED = "assisted"    # agent prepares data; user completes restricted steps in their own browser


@dataclass
class SubmitResult:
    success: bool
    confirmation: str | None = None
    reason: str | None = None


class LoginError(Exception):
    pass


class HumanActionRequired(Exception):
    """CAPTCHA / anti-bot challenge / unsupported MFA: never bypassed, handed to the user."""


CAPTCHA_HINTS = re.compile(r"captcha|recaptcha|hcaptcha|are you a robot|verify you are human|cf-challenge", re.I)
OTP_HINTS = re.compile(r"\b(otp|one[- ]time|verification code|enter the code|security code|2-step)\b", re.I)


class PlatformAdapter:
    name: str = "generic"
    domains: tuple[str, ...] = ()
    mode: Mode = Mode.AUTOMATED
    requires_login: bool = False
    login_url: str | None = None
    apply_button = re.compile(r"^(apply|apply now|apply for this job|i'?m interested)$", re.I)
    submit_button = re.compile(r"^(submit|submit application|send application|apply)$", re.I)
    success_text = re.compile(r"(application (has been )?(submitted|received)|thank you for applying|thanks for applying)", re.I)

    def session_key(self, url: str) -> str:
        """Which saved sign-in this page uses. Most sites have one; Workday has one per company."""
        return self.name

    def matches(self, url: str) -> bool:
        return any(d in url for d in self.domains)

    # ---- authentication -------------------------------------------------
    async def is_logged_in(self, page) -> bool:
        return not self.requires_login

    async def login(self, page, username: str, password: str, ask_user) -> None:
        """Generic accessible-role based login. `password` is used once and never stored.
        `ask_user(key, message)` pauses for OTP or manual steps."""
        if not self.login_url:
            raise LoginError(f"{self.name}: no supported login flow; use OAuth or assisted mode")
        await page.goto(self.login_url)
        await self._check_challenge(page)
        await page.get_by_label(re.compile(r"email|username|user id", re.I)).first.fill(username)
        pw = page.get_by_label(re.compile(r"password", re.I)).first
        if not await pw.is_visible():
            await page.get_by_role("button", name=re.compile(r"continue|next", re.I)).first.click()
        await pw.fill(password)
        await page.get_by_role("button", name=re.compile(r"sign in|log in|login|continue", re.I)).first.click()
        await page.wait_for_load_state("networkidle")
        await self._check_challenge(page)
        body = await page.inner_text("body")
        if OTP_HINTS.search(body):
            code = await ask_user("otp", f"{self.name} sent a verification code. Please enter it.")
            await page.get_by_label(OTP_HINTS).first.fill(code)
            await page.get_by_role("button", name=re.compile(r"verify|submit|continue", re.I)).first.click()
            await page.wait_for_load_state("networkidle")
            await self._check_challenge(page)
        if not await self.is_logged_in(page):
            raise LoginError(f"{self.name}: login failed (check credentials)")

    async def _check_challenge(self, page):
        html = await page.content()
        if CAPTCHA_HINTS.search(html):
            raise HumanActionRequired(f"{self.name} presented a CAPTCHA/anti-bot check. Please complete it yourself.")

    # ---- application ----------------------------------------------------
    async def open_application(self, page, job_url: str) -> None:
        await page.goto(job_url)
        await self._check_challenge(page)
        btn = page.get_by_role("button", name=self.apply_button).or_(page.get_by_role("link", name=self.apply_button))
        if await btn.count() and not await page.locator("form input, form textarea").count():
            await btn.first.click()
            await page.wait_for_load_state("domcontentloaded")

    async def is_job_active(self, page) -> bool:
        text = (await page.inner_text("body")).lower()
        return not any(p in text for p in ("no longer accepting", "job is closed", "position has been filled",
                                           "job not found", "this job has expired"))

    async def submit(self, page) -> SubmitResult:
        await self._check_challenge(page)
        await page.get_by_role("button", name=self.submit_button).last.click()
        try:
            await page.wait_for_function(
                "re => new RegExp(re, 'i').test(document.body.innerText)",
                arg=self.success_text.pattern, timeout=20000)
        except Exception:
            return SubmitResult(False, reason="No submission confirmation detected")
        text = await page.inner_text("body")
        ref = re.search(r"(reference|application) (number|id|#)[:\s]*([A-Z0-9-]{4,})", text, re.I)
        return SubmitResult(True, confirmation=ref.group(3) if ref else self.success_text.search(text).group(0))
