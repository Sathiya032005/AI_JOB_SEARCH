# JobPilot web server: includes Chromium for form automation.
FROM mcr.microsoft.com/playwright/python:v1.65.3-noble
WORKDIR /app
COPY requirements.txt .
RUN grep -v -e pywebview -e pytest requirements.txt > req.txt && pip install --no-cache-dir -r req.txt
COPY jobagent ./jobagent
ENV JOBAGENT_DATA_DIR=/data JOBAGENT_DB_URL=sqlite:////data/jobpilot.db JOBAGENT_HEADLESS=1
VOLUME /data
EXPOSE 8000
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
CMD ["uvicorn", "jobagent.api:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
