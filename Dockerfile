# JobPilot web server: includes Chromium for form automation.
FROM mcr.microsoft.com/playwright/python:v1.65.3-noble
WORKDIR /app
COPY requirements.txt .
RUN grep -v -e pywebview -e pytest requirements.txt > req.txt && pip install --no-cache-dir -r req.txt
COPY jobagent ./jobagent
COPY manage.py ./
ENV JOBAGENT_DATA_DIR=/data JOBAGENT_HEADLESS=1 DJANGO_SETTINGS_MODULE=jobagent.settings
VOLUME /data
EXPOSE 8000
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
CMD ["sh", "-c", "django-admin migrate --noinput --pythonpath . && exec uvicorn jobagent.asgi:application --host 0.0.0.0 --port 8000 --proxy-headers --lifespan off"]
