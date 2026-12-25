# JobPilot web server: includes Chromium for form automation.
FROM mcr.microsoft.com/playwright/python:v1.65.3-noble
WORKDIR /app
COPY requirements.txt .
RUN grep -v -e pywebview -e pytest requirements.txt > req.txt && pip install --no-cache-dir -r req.txt
COPY jobagent ./jobagent
COPY manage.py ./
ENV JOBAGENT_DATA_DIR=/data JOBAGENT_HEADLESS=1 DJANGO_SETTINGS_MODULE=jobagent.settings \
    PYTHONUNBUFFERED=1 JOBAGENT_RESOLVE_DNS=1 JOBAGENT_LOG_JSON=1
VOLUME /data
EXPOSE 8000
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
# Single process on purpose: login rate limits and OTP hand-off live in memory.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status==200 else 1)"
CMD ["sh", "-c", "django-admin migrate --noinput --pythonpath . && exec uvicorn jobagent.asgi:application --host 0.0.0.0 --port 8000 --proxy-headers --lifespan off"]
