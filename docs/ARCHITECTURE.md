# Architecture

One Django app (`jobagent`), one web process, PostgreSQL. No other service is required. Ollama is optional.

```
Browser, desktop window, Android WebView
        |  JSON over HTTP, bearer token
   uvicorn: route() in api/views.py  -> handlers -> PostgreSQL
        |-- job sources (httpx)          jobs/jobsearch.py
        |-- browser engine (Playwright)  applications/, career/documents.to_pdf
        |-- model (optional)             assist/ai.py -> Ollama or a cloud provider you chose
   scheduler thread (or the `automation` container)  background/automation.py
   MCP server (separate process, uses the HTTP API)  mcp_server.py
```

## Modules
| Folder | Files |
|---|---|
| `jobagent/` | `models.py`, `urls.py` (all routes), `settings.py`, `config.py`, `security.py`, `hashers.py`, `desktop.py`, `mcp_server.py` |
| `api/` | `views.py` (the `route()` helper and the first endpoints), `core_views.py`, `company_views.py`, `automation_views.py`, `interview_views.py`, `prep_views.py`, `accounts.py`, `auth.py` (tokens, rate limits), `screens.py` (pages) |
| `jobs/` | `jobsearch.py` (sources, normalising, duplicates), `matching.py` (score), `taxonomy.py` (skills, cities), `analytics.py` (filters, numbers), `employers.py` (daily reading and local search), `companies.py` (directory) |
| `applications/` | `workflow.py` (form automation and approval), `forms.py` (fields), `adapters/` (platforms), `sessions.py` (browsers, encrypted sessions), `memory.py` (saved answers), `tracker.py` (your stage, notes, history) |
| `assist/` | `ai.py` (providers), `rag.py` (index and retrieval), `assistant.py` (chat), `guides.py` (built-in guides) |
| `career/` | `resume.py` (reading), `documents.py`, `coach.py`, `skillgap.py` |
| `prep/` | `interview.py`, `interview_bank.py`, `roadmaps.py`, `roadmap_content.py`, `practice.py` (rounds, gym, streak), `aptitude.py` (question makers), `quiz_bank.py`, `ready.py` (plan for one job) |
| `background/` | `automation.py`, `notify.py` |
| `static/` | `index.html`, `js/core/` (shared parts), `js/pages/` (one file per page), `css/base.css` (colours, controls, layout), `css/pages.css`, `css/prep.css` |

The browser loads one `/app.js` and one `/app.css`. `api/screens.py` joins them from the small files, compresses them and sends them again only after a change.

## Rules the code follows
- **`status` and `stage` are different.** `Application.status` is what the form automation is doing. `Application.stage` is where you stand with the employer. Only `tracker.set_stage` changes the stage, and it writes history.
- **Sync handlers share one thread.** Anything slow (web, model) is an async handler that uses `asyncio.to_thread`. Database work uses `sync_to_async`.
- **AI is an extra.** Every feature has a rule-based path. Scores, counts and eligibility always come from rules.
- **AI output is checked.** `documents.same_facts` for reworded lines, `documents.grounded` for messages, `coach._letter_ok` for letters, `assistant._check` for answers.
- **The server marks practice.** Right answers and the clock stay on the server until a round is over.
- **Work is claimed, not locked.** The scheduler inserts an `AutomationRun` row, unique per user, task and period.

## How a match score is made
Seven parts, 0 to 1 each: skills 25, responsibilities 25, experience 15, education 10, meaning 10, location 10, salary 5. Each user can change the weights.
A part the posting says nothing about is left out and the rest are re-weighted. Skills on "nice to have" lines count 30% of a main skill.
The score is then lowered when almost nothing matches (x0.4), when far more experience is asked for (x0.85) or when the place is out of reach (x0.75).
80 and up is excellent, 65 strong, 45 moderate.

## How the assistant answers
1. Questions about lists, pay, gaps, comparisons and eligibility are answered from the database by rules.
2. Other questions search your profile, matches, documents and the guides. Word search (BM25) and, when a local embedding model is installed, similarity are merged by rank.
3. A model writes the answer from those passages with sources, or the passages are shown as they are.
