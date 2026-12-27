# JobPilot: find jobs, apply with care, prepare for interviews

Built with Django, PostgreSQL and Playwright. Runs on your own computer or on a server. AI is optional and can run locally.

| Area | What you get |
|---|---|
| **Find jobs** | One search box over every source, a match score with reasons, filters, comparison of up to four jobs |
| **Apply** | Tailored resume, cover letter and messages in PDF or Word, a tracker with stages and dates, form filling that waits for your approval |
| **Prepare** | A plan for each job, roadmaps for 43 roles, spoken or typed interview practice, timed aptitude rounds and a 40-level gym, skill gap, assistant, knowledge base |
| **Follow** | Company career pages, new openings, briefing, weekly report and reminders |

Nothing is submitted until you approve it, and JobPilot never adds a skill or result you did not give it.

More: [Architecture](docs/ARCHITECTURE.md) · [Development](docs/DEVELOPMENT.md) · [API](docs/API.md) · [Deployment](docs/DEPLOYMENT.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md)

## How to use it
1. **Profile & resume**: upload a PDF or DOCX (5 MB max). Check the details read from it, then **Save profile**.
2. **Find jobs**: type anything, such as "robotics", or leave the box empty to search by your resume. Open **Why this score** to see how a job was rated.
3. Under **More**, choose **Get ready for this job** for a plan in four steps, or create a resume or letter directly. Read it, approve it, download it.
   **Apply on site** opens the posting. **I applied** adds it to your **Tracker**.
4. For LinkedIn, Naukri, Indeed, Foundit, Glassdoor, Internshala and Google Jobs, use the ready-made search links on the same page.
5. Under **Search settings** you can change job titles and location, add company career pages (Greenhouse, Lever, Ashby, SmartRecruiters),
   and add your own search links using `{query}` and `{location}`.
6. **Settings** has the AI choice, the weight of each part of the score, and **Automation**: daily search, company checks,
   briefing and reminders. Automation is off until you turn it on, and it never applies for you.

### Where results come from
| Source | Needs a key? | Covers |
|---|---|---|
| Remotive, Jobicy, Remote OK, Himalayas, We Work Remotely | No | Remote jobs |
| The Muse | No | Mostly the US. In December 2026 it refused automated requests, so it often shows as unavailable |
| Arbeitnow | No | Mostly Europe and remote |
| Career pages of about 125 employers | No | Read once a day while JobPilot runs, about 23,700 openings in December 2026, some 500 of them in India. The first reading takes about 5 minutes. `JOBAGENT_EMPLOYER_JOBS=0` turns it off |
| Company career pages you add | No | Whatever that company posts |
| [Adzuna](https://developer.adzuna.com/) | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` (country: `ADZUNA_COUNTRY`, default `in`) | Local jobs, including on-site roles in India |
| [SerpApi](https://serpapi.com/) Google Jobs | `SERPAPI_KEY` | Google's job listings |

Without an Adzuna or SerpApi key you will see mostly remote jobs and jobs at larger technology companies. The keys are read from environment variables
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
  To move them, make a [backup](#backup-and-restore) on the old computer and restore it on the new one after the first start.
  Resume files and keys are separate: copy the JobPilot folder too. Or simply create a new account and upload your resume again, which takes a minute.
- `.venv` is rebuilt by the install command above.

### Every day after that
```powershell
cd AI_JOB_SEARCH
.\run.ps1            # Docker Desktop must be running
```
**Slow to start?** The usual reason is memory. Docker, VS Code and a local AI model together can fill 8 GB, and then everything waits for the disk.
Stop Docker containers of other projects, close programs you don't need, and if Docker does not answer, restart Docker Desktop.

To get the latest code: `git pull`, then `.venv\Scripts\python -m pip install -r requirements.txt` and `.\run.ps1`.

### Desktop window instead of the browser
After `run.ps1` has been run once, with Docker Desktop running:
```powershell
.venv\Scripts\python installers\jobpilot_desktop.py
```

### More job results (optional)
Add your own `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` (free from [developer.adzuna.com](https://developer.adzuna.com/), for
local jobs including India) or `SERPAPI_KEY` to `.env`, then restart the app.

### AI (optional)
Everything works without a model. With one, wording improves and the assistant can answer open questions.
Install [Ollama](https://ollama.com), then:
```powershell
ollama pull llama3.2:3b          # writing and answers, about 2 GB
ollama pull nomic-embed-text     # search by meaning
```
JobPilot finds it by itself, and your data stays on the computer. Gemini, OpenAI and Anthropic also work: put a key in `.env`
and choose the provider in **Settings**. They then receive your resume and job text. See `.env.example`.
On a computer with 8 GB of memory, the first answer can take a minute while the model loads.

### Email, Telegram and company background (optional)
Reminders always reach the inbox in the app. To get them by email or Telegram, fill in the `EMAIL_*` or `TELEGRAM_BOT_TOKEN`
values in `.env`. Company background from Wikipedia needs `WIKIPEDIA_CONTACT`, because Wikipedia asks for a contact address.

### Use JobPilot from an AI assistant (MCP)
Programs such as Claude Desktop can search jobs, compare them and draft documents through `jobagent/mcp_server.py`.
**Settings → Connect an AI assistant** shows the setup. No MCP tool can apply, approve or delete.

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

**Windows .exe:** `.\installers\build_desktop.ps1` builds `dist\JobPilot\JobPilot.exe`. It also needs a PostgreSQL server, with its
settings in `%LOCALAPPDATA%\JobPilot\.env`.

**Online (Linux server with Docker):** copy `.env.example` to `.env`, fill in the two keys, your domain and a database
password, then `docker compose up -d`. Caddy gets the HTTPS certificate. The site can then be installed on a phone
from the browser menu (**Install app** / **Add to Home Screen**).

### Where the data is
| Data | Location |
|---|---|
| Accounts, profiles, jobs, applications | PostgreSQL (Docker volume `postgres-data`) |
| Resume files and security keys | `%LOCALAPPDATA%\JobPilot` (on a server: volume `jobpilot-data` and `.env`) |

`docker compose down` keeps the data; **`docker compose down -v` deletes it**.

### Backup and restore
Back up, and keep a copy of your keys and resume files with it:
```
docker compose exec db pg_dump -U jobpilot --clean --if-exists -f /tmp/backup.sql jobpilot
mkdir backups -Force
docker compose cp db:/tmp/backup.sql backups/backup.sql
```
Restore. This **replaces** what is in the database now, so stop the app first. If anything goes wrong, nothing is changed:
```
docker compose cp backups/backup.sql db:/tmp/backup.sql
docker compose exec db psql -U jobpilot -d jobpilot -q -1 -v ON_ERROR_STOP=1 -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public" -f /tmp/backup.sql
```
Don't use `pg_dump ... > backup.sql` in PowerShell. It changes the file's encoding, and the backup can't be restored.
The backup holds personal data. Git ignores `*.sql` files; don't share them.

### Coming from the SQLite version
Into an empty database: `.venv\Scripts\python manage.py import_sqlite jobagent.db`

### Tests
With the database running: `.venv\Scripts\python -m pytest`

## Folders
| Folder | What is in it |
|---|---|
| `jobagent/api/` | HTTP endpoints, sign-in, and `screens.py`, which serves the pages |
| `jobagent/jobs/` | Job sources, employers and companies, the match score, known skills and cities |
| `jobagent/applications/` | Form filling and approval, one adapter per platform, encrypted sessions, saved answers, the tracker |
| `jobagent/career/` | Resume reading, resumes and letters, resume tips, skill gap |
| `jobagent/prep/` | Interview practice, timed rounds, roadmaps, the plan for one job |
| `jobagent/assist/` | AI providers, search over your own data, the assistant, built-in guides |
| `jobagent/background/` | Scheduled searches and reminders, inbox, email and Telegram |
| `jobagent/static/` | The screens: `js/core`, `js/pages` (one file per page), `css`, `fonts` |
| `jobagent/` itself | Database models and migrations, settings, security, the desktop window and the MCP server |
| `installers/` | Windows .exe and Android app builds |
| `docs/` | Architecture, API, deployment, development |
| `tests/` | Automated tests |
| `backups/` and `dist/` | Your database backups and built apps. Git ignores both |

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) lists every file.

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
- Password reset by email. Account email addresses are not verified either.
- Map view of jobs.
- LinkedIn, Indeed, Naukri and similar sites are opened through links only. Their terms do not allow automated collection.
- Listing the jobs of companies that use Workday. You can still follow such a company by its link.
- Payments, plans, credits, referrals, a public leaderboard and an admin area for running JobPilot as a paid service.

## Not tested with the real service yet
Adzuna, SerpApi, Gemini, OpenAI, Anthropic, email, Telegram and the browser's speech-to-text were tested only with simulated answers.
Ollama and the job sources that need no key were tested for real.

## Android app (APK)
`.\installers\build_apk.ps1` builds `dist\JobPilot.apk`, a thin app that shows JobPilot from your PC on your phone
(the server, database and browser engine stay on the PC).

1. On the PC, start the server so the phone can reach it (PowerShell): `$env:JOBAGENT_LAN="1"; $env:JOBAGENT_HOST="0.0.0.0"; .venv\Scripts\python run.py`
   and allow Python through Windows Firewall (private networks) when asked.
2. Find the PC's Wi-Fi address with `ipconfig` (e.g. `192.168.1.10`).
3. Copy `JobPilot.apk` to the phone, open it, allow "install unknown apps", install.
4. Open JobPilot, enter `http://<PC address>:8000`, press Connect. Menu (⋮) → Change server to switch later.
