
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpq-dev \
        gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN python -m pip install \
    --no-cache-dir \
    --retries 10 \
    --timeout 120 \
    --index-url https://pypi.org/simple \
    -r requirements.txt

COPY . .

RUN groupadd --gid 10001 celery \
    && useradd --uid 10001 --gid celery --no-create-home celery \
    && mkdir -p /var/run/celery \
    && chown -R celery:celery /app /var/run/celery

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "src.wsgi:application"]
