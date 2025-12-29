# service-hub (helpdesk demo)

Учебный mono-repo с тремя сервисами: api-gateway, ticket-service и notification-service. Все сервисы на FastAPI, взаимодействуют через HTTP и Kafka и запускаются локально через Docker Compose.

## Быстрый старт
- Создать venv: `uv venv --python 3.13.7 .venv`
- Активировать venv (bash/zsh): `source .venv/bin/activate`
- Установить зависимости (локальный запуск/тесты):
  - `uv pip install -r services/api-gateway/requirements.txt`
  - `uv pip install -r services/ticket-service/requirements.txt`
  - `uv pip install -r services/notification-service/requirements.txt`
- Поднять всю систему: `make up`
- Логи: `make logs`
- Остановить и очистить: `make down`

## Сервисы и порты
- api-gateway — 8000
- ticket-service — 8001
- notification-service — 8002
- PostgreSQL — 15432 (host) → 5432 (контейнер)
- Kafka — 9092

## Примеры запросов
1. Получить JWT:
   ```bash
   curl -X POST http://localhost:8000/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username": "alice"}'
   ```
   Ответ содержит `access_token`.
2. Создать заявку:
   ```bash
   TOKEN=<access_token>
   curl -X POST http://localhost:8000/tickets \
     -H "Authorization: Bearer $TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"title": "Need help", "description": "demo", "priority": "high"}'
   ```
3. Получить список заявок:
   ```bash
   curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/tickets
   ```
4. Обновить статус:
   ```bash
   curl -X PATCH http://localhost:8000/tickets/<ticket_id> \
     -H "Authorization: Bearer $TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"status": "in_progress"}'
   ```

## Проверка уведомлений
notification-service пишет полученные события в лог. После создания заявки убедитесь в логах:
```bash
docker compose logs -f notification-service | grep NOTIFY
```

## Тесты
Запуск всех unit-тестов: `make test`

## Docker Compose
`docker-compose.yml` поднимает:
- PostgreSQL
- Zookeeper + Kafka (bitnami)
- api-gateway
- ticket-service
- notification-service

Зависимости сервисов проверяются через healthchecks и собственные retry-циклы при подключении к Kafka/PostgreSQL.
