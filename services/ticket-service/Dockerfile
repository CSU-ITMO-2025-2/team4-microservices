FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

COPY services/ticket-service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY services/ticket-service/app ./app
COPY services/ticket-service/alembic.ini ./alembic.ini
COPY services/ticket-service/migrations ./migrations

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
