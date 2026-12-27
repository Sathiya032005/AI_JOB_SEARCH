# Assessment before the 2.0 upgrade

Date: 2026-12-26. This is the starting point the upgrade was planned from. See [CHANGELOG](../CHANGELOG.md) for what was built.

## What existed

A single Django 5 app (`jobagent`) on PostgreSQL, served by one uvicorn process, with a one-file web app, a Windows desktop window and an Android WebView. 95 tests.

| Requested area | State before | Notes |
|---|---|---|
| Accounts, isolation, rate limits, export, deletion | Already implemented | Signed bearer tokens, so there are no cookies and no CSRF surface |
| Resume reading (PDF, DOCX) | Already implemented | One profile per user, stored as JSON |
| Job discovery | Partly | 7 keyless sources, Adzuna, SerpApi, 3 career page systems |
| Matching | Partly | Fixed formula, no education, salary, optional skills or reasons |
| Form filling with approval | Already implemented | Approval is tied to a hash of the reviewed answers |
| Cover letters, resume tips | Partly | One letter type, text only, Anthropic only |
| Dashboard | Partly | Counts, funnel, weekly chart |
| Application tracker | Partly | Tracked automation status only, not the hiring stage |
| Resume builder, DOCX and PDF export | Missing | |
| Assistant, search over own data | Missing | |
| Model provider choice, local models | Missing | |
| Skill gap, companies, knowledge base, interview coach | Missing | |
| Scheduled searches, briefings, reminders, notifications | Missing | |
| MCP server | Missing | |

## Risks found

| Risk | Decision |
|---|---|
| Two fields could both mean "applied" | `status` stays with the automation. A new `stage` belongs to the user. JobPilot refuses to submit a job already marked as applied |
| A slow AI call would block every request, because sync handlers share one thread | Model and web calls run outside that thread |
| Models invent or drop facts | Every reworded line is compared with the original and rejected if a number, skill or name changed |
| A cloud key would silently send resumes out | Cloud models need an explicit choice |
| Existing data | Migrations only add. Tested on a copy of the real database |

## Choices that differ from the brief

| Brief | Chosen | Why |
|---|---|---|
| Celery and Redis | A scheduler that claims work through a unique database row | One server, 7 GB of memory. The brief allows a lighter option |
| pgvector or FAISS | Vectors in PostgreSQL JSON, compared in Python | A user has hundreds of passages, not millions. No database image change |
| LangChain or LlamaIndex | About 150 lines of our own code | Fewer dependencies to keep safe |
| Django REST Framework | The existing router with pydantic | Already in use, and it can describe itself at `/openapi.json` |
| JobSpy | Left out | It scrapes LinkedIn, Indeed and Glassdoor, which their terms forbid. Ready-made search links are used instead |
| Separate Django apps per module | Separate files in one app | Moving models between apps risks existing data |
