# Deployment

## On your own computer
`.\run.ps1`, as in the [README](../README.md). Install [Ollama](https://ollama.com) and run `ollama pull llama3.2:3b` and `ollama pull nomic-embed-text` for local AI. This is optional.

## On a Linux server
```bash
cp .env.example .env     # fill in the two keys, the database password and DOMAIN
docker compose up -d --build
```
This starts PostgreSQL, the web app, the automation worker and Caddy, which gets the HTTPS certificate.
- Keep one `jobpilot` container. Sign-in limits and one-time codes are in its memory.
- For Ollama on the same server, set `OLLAMA_BASE_URL=http://host.docker.internal:11434`. On Linux also add `extra_hosts: ["host.docker.internal:host-gateway"]` to both services and let Ollama listen on the Docker network. Don't expose Ollama to the internet.
- Memory: about 2 GB without a model. Add 4 GB for a 3B model.

## Updating
```bash
docker compose exec db pg_dump -U jobpilot --clean --if-exists -f /tmp/backup.sql jobpilot
mkdir -p backups && docker compose cp db:/tmp/backup.sql backups/backup.sql
git pull && docker compose up -d --build
```
Database changes are applied when the app starts. Always take the backup first.

## Daily backup (Linux, cron)
```
0 3 * * * cd /srv/jobpilot && docker compose exec -T db pg_dump -U jobpilot jobpilot | gzip > backups/$(date +\%F).sql.gz && find backups -name '*.gz' -mtime +14 -delete
```
Also back up `.env` (without its keys, saved sessions can't be read) and the `jobpilot-data` volume, which holds resume files. Practise a restore once.

## Phone
Use the HTTPS address in the phone's browser and choose Install app, or enter it in the Android app.

## MCP
```json
{"mcpServers": {"jobpilot": {"command": "D:/AI_JOB_SEARCH/.venv/Scripts/python.exe", "args": ["-m", "jobagent.mcp_server"],
  "cwd": "D:/AI_JOB_SEARCH", "env": {"PYTHONPATH": "D:/AI_JOB_SEARCH", "JOBPILOT_URL": "http://127.0.0.1:8000", "JOBPILOT_TOKEN": "<copy from Settings>"}}}}
```
The token lasts 7 days by default (`JOBAGENT_TOKEN_TTL_H`).
