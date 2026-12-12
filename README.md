# Job Application Agent (Python + Playwright)

Fills job applications from a user's confirmed profile and its saved answers. Nothing
is submitted until the user approves the full review.

## Three ways to use JobPilot

### 1. Windows desktop app
```
.uild_desktop.ps1          # creates dist\JobPilot\JobPilot.exe
```
Double-click `dist\JobPilot\JobPilot.exe`. To share it, zip the whole `dist\JobPilot` folder. On first start it downloads
the browser engine once (about 150 MB). Your data and keys are stored in `%LOCALAPPDATA%\JobPilot`.

### 2. Online website (any Linux server with Docker)
```
cp .env.example .env         # fill in the two keys and your domain
docker compose up -d
```
Caddy obtains an HTTPS certificate for your domain automatically. Back up the `jobpilot-data` volume and your `.env` keys:
if you lose the keys, saved sessions can't be decrypted and everyone has to sign in again.

### 3. Mobile app (Android / iPhone)
JobPilot is an installable web app (PWA). Open your online site in Chrome on Android and choose **Install app**,
or in Safari on iPhone choose **Share → Add to Home Screen**. It gets its own icon and opens full-screen.
Installing needs the HTTPS website from option 2.

### Developer mode
```
python -m venv .venv && .venv\Scriptsctivate
pip install -r requirements.txt && playwright install chromium
set JOBAGENT_ENCRYPTION_KEY=<output of: python -m jobagent.security>
set JOBAGENT_SECRET_KEY=<any long random string>
uvicorn jobagent.api:app --reload     # open http://127.0.0.1:8000
pytest
```

## Modules
| File | Purpose |
|---|---|
| `jobagent/db.py` | Models, including `user_application_answers`, `application_question_templates`, `user_platform_credentials`, `user_platform_sessions`, `user_consent_records` and `application_review_records` |
| `jobagent/memory.py` | Sorts questions into categories (e.g. expected CTC = expected salary), keeps current and expected salary apart, checks answers, and asks again for sensitive questions |
| `jobagent/forms.py` | Detects fields from DOM labels, ARIA attributes, fieldsets and select options, then plans, fills and checks them |
| `jobagent/sessions.py` | Separate browser context per user and platform, Fernet-encrypted session state (stored only with consent), OTP pause and resume, browser crash recovery |
| `jobagent/adapters/` | One adapter per platform, each set to AUTOMATED or ASSISTED mode |
| `jobagent/workflow.py` | Status flow: queued → awaiting_answers → awaiting_review → approved → submitted / failed / assisted |
| `jobagent/api.py` | REST endpoints for accounts, OTP input, notifications, saved answers, applications, review, decision and submit |
| `jobagent/auth.py` | Password hashing (PBKDF2), signed login tokens, protection against password guessing |
| `jobagent/static/` | The app screens (`index.html`), PWA manifest, service worker, icons |
| `jobagent/desktop.py` | Desktop window: starts the server and downloads the browser engine on first run |

## Guarantees
- **No stored passwords.** A password is used for a single login and then dropped. A session (cookies) is saved only if the user consents, and it is encrypted.
- **No bypassing site protection.** A CAPTCHA or anti-bot check raises `HumanActionRequired`, and the user completes that step.
- **Approval is tied to what the user saw.** Approval is linked to a hash of the review screen. Any edit cancels the approval. If the form changes before submission, the agent stops.
- **No duplicates.** Each user can apply to a given job (`user_id, job_id`) only once. Failed applications can be retried.
- **Success only when confirmed.** A submission counts as successful only when the site shows a confirmation. Otherwise it is saved as FAILED, with the reason.
- **Sensitive questions are always asked.** Work authorisation, visa, demographic, disability, criminal-history and legal-declaration questions are never auto-filled.

## Platform policy
LinkedIn, Indeed, Naukri, Glassdoor, Foundit, Wellfound and Internshala run in **assisted mode**: the agent prepares the answers and the user submits on the site. Greenhouse, Lever, SmartRecruiters, Workday and company career pages are automated. Check each site's current terms before changing a mode.

## Not built yet
Password reset by email, job search and scraping, resume parsing, a match-scoring step, and LLM question interpretation (`classify_question` accepts an `llm` object as an optional hook).
