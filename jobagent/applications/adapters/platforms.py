"""Platform-specific adapters.

Policy: job boards whose terms of service prohibit automated access or applying
(LinkedIn, Indeed, Naukri, Glassdoor, Foundit, Wellfound, Internshala) run in
ASSISTED mode. The agent prepares and validates every answer and opens the page,
and the user submits there. ATS-hosted public application forms (Greenhouse,
Lever, SmartRecruiters, Workday, company career pages) run in AUTOMATED mode,
and they still submit only after explicit approval. Review each platform's current
terms before you change a mode.
"""
import re
from urllib.parse import urlsplit

from .base import Mode, PlatformAdapter


class GreenhouseAdapter(PlatformAdapter):
    name = "greenhouse"
    domains = ("boards.greenhouse.io", "job-boards.greenhouse.io")
    success_text = re.compile(r"(thank you for applying|application (has been )?(submitted|received))", re.I)


class LeverAdapter(PlatformAdapter):
    name = "lever"
    domains = ("jobs.lever.co",)

    async def open_application(self, page, job_url: str) -> None:
        url = job_url.rstrip("/")
        await page.goto(url if url.endswith("/apply") else url + "/apply")
        await self._check_challenge(page)


class SmartRecruitersAdapter(PlatformAdapter):
    name = "smartrecruiters"
    domains = ("jobs.smartrecruiters.com",)
    apply_button = re.compile(r"^(i'?m interested|apply now)$", re.I)


class WorkdayAdapter(PlatformAdapter):
    """Workday tenants each require their own candidate account."""
    name = "workday"
    domains = ("myworkdayjobs.com",)
    requires_login = True

    def session_key(self, url: str) -> str:
        return f"workday:{(urlsplit(url).hostname or 'unknown').lower()}"[:64]

    async def is_logged_in(self, page) -> bool:
        return await page.get_by_role("button", name=re.compile(r"sign out|account settings", re.I)).count() > 0

    async def login(self, page, username, password, ask_user):
        await page.get_by_role("button", name=re.compile(r"sign in", re.I)).first.click()
        await page.get_by_label(re.compile(r"email", re.I)).fill(username)
        await page.get_by_label(re.compile(r"password", re.I)).first.fill(password)
        await page.get_by_role("button", name=re.compile(r"^sign in$", re.I)).last.click()
        await page.wait_for_load_state("networkidle")
        await self._check_challenge(page)


class _AssistedBoard(PlatformAdapter):
    mode = Mode.ASSISTED
    requires_login = True


class LinkedInAdapter(_AssistedBoard):
    name, domains = "linkedin", ("linkedin.com",)


class IndeedAdapter(_AssistedBoard):
    name, domains = "indeed", ("indeed.com", "indeed.co.in")


class NaukriAdapter(_AssistedBoard):
    name, domains = "naukri", ("naukri.com",)


class GlassdoorAdapter(_AssistedBoard):
    name, domains = "glassdoor", ("glassdoor.com", "glassdoor.co.in")


class FounditAdapter(_AssistedBoard):
    name, domains = "foundit", ("foundit.in",)


class WellfoundAdapter(_AssistedBoard):
    name, domains = "wellfound", ("wellfound.com",)


class IntershalaAdapter(_AssistedBoard):
    name, domains = "internshala", ("internshala.com",)


class CompanyCareersAdapter(PlatformAdapter):
    """Fallback for official company career pages: generic semantic detection."""
    name = "company_site"

    def matches(self, url):
        return True


ADAPTERS: list[PlatformAdapter] = [
    GreenhouseAdapter(), LeverAdapter(), SmartRecruitersAdapter(), WorkdayAdapter(),
    LinkedInAdapter(), IndeedAdapter(), NaukriAdapter(), GlassdoorAdapter(), FounditAdapter(),
    WellfoundAdapter(), IntershalaAdapter(), CompanyCareersAdapter(),
]


def adapter_for(url: str) -> PlatformAdapter:
    return next(a for a in ADAPTERS if a.matches(url))
