---
name: implement-payments-service
description: План и порядок реализации тестового задания «асинхронный сервис процессинга платежей» (payments + outbox + consumer + DLQ) на этом шаблоне
---

# Реализация тестового задания

Перед стартом перечитать `CLAUDE.md` и `.claude/rules/payments-domain.md`. Идти этапами, после каждого — `make format && make python-lint`.

1. **Расчистка шаблона**: убрать Ozon-код (handlers/views/containers/`app/__init__.py`), Playwright, in-memory DB; зависимости `playwright` — убрать из pyproject только с согласия пользователя. Оставить каркас: config, DI, db, queue.
2. **Конфиг**: в `EnvSecrets` — `DB_DSN`, `RABBITMQ_DSN`, имена exchange/очередей (`payments.new`, DLQ), `WEBHOOK_TIMEOUT`, `MAX_ATTEMPTS=3`; обновить `.env_example`.
3. **Модели + alembic**: `clients`, `payments` (UNIQUE client_id+idempotency_key, request_hash), `outbox` (id, event_type, payload JSON, created_at, published_at, attempts). Миграция руками проверить.
4. **Слои**: schemas → repo → service (`create_payment` с идемпотентностью и outbox в одной транзакции, `get_payment`).
5. **API**: `POST /api/v1/clients` (регистрация, выдача ключа), роутер `/api/v1/payments`, зависимость X-API-Key → клиент, обязательный Idempotency-Key, 202, 409 при конфликте тела.
6. **Outbox-публикатор**: фоновый цикл (SKIP LOCKED), публикация в exchange → `payments.new`, пометка published.
7. **Consumer** (`app/main.py`): топология с DLX/DLQ, обработка, эмуляция шлюза, апдейт статуса, webhook с 3 retry/экспонента, после исчерпания — nack(requeue=False) → DLQ.
8. **Docker**: `docker-compose.yaml` с сервисами postgres, rabbitmq, api, consumer (+ outbox-публикатор внутри consumer или отдельным сервисом), healthchecks, `alembic upgrade head` при старте api.
9. **Тесты**: идемпотентность, 401, 404, outbox пишется в одной транзакции, consumer (TestRabbitBroker, мок httpx), retry→DLQ.
10. **README**: запуск (`docker compose up --build`), примеры curl (создание с Idempotency-Key, повтор, GET), схема потока, решения и допущения.

Финал: прогнать скил `check`, затем реальный `docker compose up` и сквозной сценарий (только с согласия пользователя).
