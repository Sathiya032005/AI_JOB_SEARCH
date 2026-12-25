# JobPilot: job search and application assistant

Built with Django, PostgreSQL and Playwright.

Upload a resume, get a ranked list of matching jobs, and apply. JobPilot can also prepare
application answers from your confirmed profile; nothing is submitted until you approve it.

## How to use it
1. **Profile & resume**: upload a PDF or DOCX (5 MB max). Check the details read from it, then **Save profile**.
2. **Find jobs**: press **Search for jobs**. Each result shows a match score, the skills you have and the ones it also asks for.
3. **Apply on site** opens the posting. Press **I applied** to keep track.
4. For LinkedIn, Naukri, Indeed, Foundit, Glassdoor, Internshala and Google Jobs, use the ready-made search links on the same page.
5. Under **Search settings** you can change job titles and location, add company career pages (Greenhouse, Lever, Ashby),
   and add your own search links using `{query}` and `{location}`.

### Where results come from
| Source | Needs a key? | Covers |
|---|---|---|
| Remotive, Jobicy, Remote OK | No | Remote jobs |
| Arbeitnow | No | Mostly Europe and remote |
| Company career pages you add | No | Whatever that company posts |
| [Adzuna](https://developer.adzuna.com/) | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` (country: `ADZUNA_COUNTRY`, default `in`) | Local jobs, including on-site roles in India |
| [SerpApi](https://serpapi.com/) Google Jobs | `SERPAPI_KEY` | Google's job listings |

Without an Adzuna or SerpApi key you will see mostly remote jobs. The keys are read from environment variables
(`.env` with Docker). Adzuna and SerpApi have not been tested with real keys yet.

## Quick start: clone and run on another computer

Install three programs first, then run a few commands.

| Install | Why | Check it works |
|---|---|---|
| [Git](https://git-scm.com/downloads) | to download the project | `git --version` |
| [Python 3.12](https://www.python.org/downloads/) (Windows: tick **Add python.exe to PATH**) | runs the app | `python --version` |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | runs the PostgreSQL database | `docker --version` |

### Windows (PowerShell)
```powershell
git clone git@github.com:Sathiya032005/AI_JOB_SEARCH.git
cd AI_JOB_SEARCH
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```
Start **Docker Desktop** and wait until it says it is running. Then:
```powershell
.\run.ps1
```
Open **http://127.0.0.1:8000**, click **Create an account**, upload your resume, save your profile and press
**Search for jobs**. Press `Ctrl+C` in PowerShell to stop the app.

If PowerShell says running scripts is disabled, use `powershell -ExecutionPolicy Bypass -File .\run.ps1`.
If `git clone` with `git@github.com:` asks for a key, use the HTTPS address instead:
`https://github.com/Sathiya032005/AI_JOB_SEARCH.git`.

### macOS or Linux (not tested yet)
```bash
git clone git@github.com:Sathiya032005/AI_JOB_SEARCH.git
cd AI_JOB_SEARCH
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # then open .env and set POSTGRES_PASSWORD=any-password-you-like
docker compose up -d --wait db
.venv/bin/python run.py
```
On Linux the browser engine may need system libraries: `.venv/bin/python -m playwright install-deps chromium`.

### What happens on the first run
`run.ps1` and `run.py` do these for you, so you do not have to:
1. Create a database password and save it in `.env` (Windows script only; on macOS/Linux you set it in the step above).
2. Start PostgreSQL in Docker on port **5433**.
3. Create the database tables.
4. Create the security keys, saved in `%LOCALAPPDATA%\JobPilot\keys.json` (macOS/Linux: `~/.local/share/JobPilot/keys.json`).
5. Download the browser engine. This is why the first start takes a few minutes.

### What is not in the download
Git does not carry these, so they are **empty or new on every computer**:
- `.env` (your passwords and optional API keys) is created fresh.
- **Your account, saved profile, jobs and answers.** The database lives on the computer where you ran the app.
  To move them, run `docker compose exec db pg_dump -U jobpilot --clean --if-exists jobpilot > backup.sql` on the old computer and, on the
  new one after the first start, `docker compose exec -T db psql -U jobpilot jobpilot < backup.sql`. Resume files and keys are
  separate: copy the JobPilot folder too. Or simply create a new account and upload your resume again, which takes a minute.
- `.venv` is rebuilt by the install command above.

### Every day after that
```powershell
cd AI_JOB_SEARCH
.\run.ps1            # Docker Desktop must be running
```
To get the latest code: `git pull`, then `.venv\Scripts\python -m pip install -r requirements.txt` and `.\run.ps1`.

### Desktop window instead of the browser
After `run.ps1` has been run once, with Docker Desktop running:
```powershell
.venv\Scripts\python jobpilot_desktop.py
```

### More job results (optional)
Add your own `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` (free from [developer.adzuna.com](https://developer.adzuna.com/), for
local jobs including India) or `SERPAPI_KEY` to `.env`, then restart the app.

### If something goes wrong
| Message | What to do |
|---|---|
| `Could not start PostgreSQL` | Start Docker Desktop and wait for it to finish starting |
| `docker` is not recognized | Install Docker Desktop, then close and reopen PowerShell |
| Page opens but shows "Something went wrong" through a tunnel or domain | Add the address to `DJANGO_ALLOWED_HOSTS` in `.env` (`.devtunnels.ms` is already allowed) |
| `pip install` fails on `pywebview` (Linux) | It is only for the desktop window; remove that line from `requirements.txt` and install again |
| `port is already allocated` | Another program uses port 5433: add `POSTGRES_PORT=5434` to `.env` |
| Port 8000 already in use | Close the other copy of the app, or run `$env:JOBAGENT_PORT = "8001"` first |
| `password authentication failed` | `.env` doesn't have the password the database was created with; restore that `.env` |
| `'python' is not recognized` | Reinstall Python with **Add python.exe to PATH** ticked |

### Other ways to run it
**Your own PostgreSQL server:** set the `POSTGRES_*` values (or `DATABASE_URL`) in `.env` and run
`.venv\Scripts\python run.py`.

**Windows .exe:** `.\build_desktop.ps1` builds `dist\JobPilot\JobPilot.exe`. It also needs a PostgreSQL server, with its
settings in `%LOCALAPPDATA%\JobPilot\.env`.

**Online (Linux server with Docker):** copy `.env.example` to `.env`, fill in the two keys, your domain and a database
password, then `docker compose up -d`. Caddy gets the HTTPS certificate. The site can then be installed on a phone
from the browser menu (**Install app** / **Add to Home Screen**).

### Where the data is
| Data | Location |
|---|---|
| Accounts, profiles, jobs, applications | PostgreSQL (Docker volume `postgres-data`) |
| Resume files and security keys | `%LOCALAPPDATA%\JobPilot` (on a server: volume `jobpilot-data` and `.env`) |

`docker compose down` keeps the data; **`docker compose down -v` deletes it**. Back up with
`docker compose exec db pg_dump -U jobpilot jobpilot > backup.sql`, and keep a copy of your keys and resume files.

### Coming from the SQLite version
Into an empty database: `.venv\Scripts\python manage.py import_sqlite jobagent.db`

### Tests
With the database running: `.venv\Scripts\python -m pytest`

## Modules
| File | Purpose |
|---|---|
| `jobagent/resume.py` | Reads PDF/DOCX resumes into profile suggestions |
| `jobagent/jobsearch.py` | Job sources, ranking and job-board search links |
| `jobagent/matching.py`, `taxonomy.py` | Match score and the known skills and cities |
| `jobagent/models.py`, `migrations/`, `settings.py` | Django models and PostgreSQL settings |
| `jobagent/memory.py` | Sorts questions into categories (e.g. expected CTC = expected salary), keeps current and expected salary apart, checks answers, and asks again for sensitive questions |
| `jobagent/forms.py` | Detects fields from DOM labels, ARIA attributes, fieldsets and select options, then plans, fills and checks them |
| `jobagent/sessions.py` | Separate browser context per user and platform, Fernet-encrypted session state (stored only with consent), OTP pause and resume, browser crash recovery |
| `jobagent/adapters/` | One adapter per platform, each set to AUTOMATED or ASSISTED mode |
| `jobagent/workflow.py` | Status flow: queued → awaiting_answers → awaiting_review → approved → submitted / failed / assisted |
| `jobagent/views.py`, `urls.py` | Django endpoints for accounts, OTP input, notifications, saved answers, applications, review, decision and submit |
| `jobagent/auth.py` | Signed login tokens and protection against password guessing (Django hashes the passwords) |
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
LinkedIn, Indeed, Naukri, Glassdoor, Foundit, Wellfound and Internshala run in **assisted mode**: the agent prepares the answers and the user submits on the site. Greenhouse, Lever, SmartRecruiters, Workday and company career pages are set to automated, but any page with a CAPTCHA is handed back to the user. Live Greenhouse and Lever pages tested in December 2026 both triggered this, so expect to submit those yourself. Check each site's current terms before changing a mode.

## AI assistant skills
`.claude/skills/` holds skills from [skills.sh](https://skills.sh) that Claude Code uses when working on this project.
They are development aids and are not part of the app. See `.claude/skills/README.md`.

## Not built yet
Password reset by email, scheduled searches with alerts, tailoring a resume per job inside the app, and LLM question interpretation (`classify_question` accepts an `llm` object as an optional hook).

## Android app (APK)
`build_apk.ps1` builds `dist\JobPilot.apk`, a thin app that shows JobPilot from your PC on your phone
(the server, database and browser engine stay on the PC).

1. On the PC, start the server so the phone can reach it (PowerShell): `$env:JOBAGENT_LAN="1"; $env:JOBAGENT_HOST="0.0.0.0"; .venv\Scripts\python run.py`
   and allow Python through Windows Firewall (private networks) when asked.
2. Find the PC's Wi-Fi address with `ipconfig` (e.g. `192.168.1.10`).
3. Copy `JobPilot.apk` to the phone, open it, allow "install unknown apps", install.
4. Open JobPilot, enter `http://<PC address>:8000`, press Connect. Menu (⋮) → Change server to switch later.
