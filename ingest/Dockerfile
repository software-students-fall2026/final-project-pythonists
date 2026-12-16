FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

RUN pip install --no-cache-dir pipenv
COPY ingest/Pipfile ingest/Pipfile.lock ./
RUN pipenv install --system --deploy

COPY ingest/ .
COPY db/seed ./seed
ENV SEED_DIR=/app/seed
CMD ["python", "main.py"]