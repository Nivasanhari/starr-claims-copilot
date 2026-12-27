FROM python:3.11-slim AS lightsail
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_THREAD_LIMIT=1
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 claims && mkdir -p /srv/runtime && chown claims /srv/runtime
EXPOSE 8000
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]

ENV LLM_PROVIDER=bedrock
COPY requirements-runtime.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements-runtime.txt
COPY app/ app/
RUN chmod -R a+rX /srv/app
USER claims
