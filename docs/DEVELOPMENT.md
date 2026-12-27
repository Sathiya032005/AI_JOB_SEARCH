# Development

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
docker compose up -d --wait db
.venv\Scripts\python -m pytest
```
Tests make their own database, never call the network and never call a model. Set `POSTGRES_DB=another_name` to run two test runs at once.

- **New endpoint:** write `handler(request, uid)`, add `path(..., route(GET=handler))` to the module's `urlpatterns`. It appears in `/openapi.json` by itself. Add a second-user test.
- **New table:** add the model, run `python manage.py makemigrations jobagent`. Link it to `User` so export and account deletion include it. Only add columns with defaults.
- **New job source:** write `async def name(client, c, prefs) -> list[Posting]` in `jobs/jobsearch.py` and add it to `active_sources()`. Use published APIs or feeds only.
- **New career page system:** add it to `parse_board` and `company_board`.
- **New screen:** add a file to `static/js/pages/` and its name to `SCRIPTS` in `api/screens.py`. Escape every server value with `esc()`. Raise `CACHE` in `sw.js`.

`.claude/skills/` holds reviewed skills from skills.sh for Claude Code. They are not part of the app.
