FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    SPECTRACE_HOST=0.0.0.0 SPECTRACE_PORT=8000 SPECTRACE_RUNS=/data/runs

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY spectrace ./spectrace
COPY scripts ./scripts
COPY fixtures ./fixtures

RUN useradd --create-home --uid 10001 app && mkdir -p /data/runs && chown -R app /data
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)" || exit 1
CMD ["python", "-m", "spectrace", "serve"]
