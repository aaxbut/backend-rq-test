# Тестовое: асинхронный сервис процессинга платежей

Репозиторий — шаблон (FastAPI + FastStream/RabbitMQ + SQLAlchemy async + wireup DI) под тестовое задание из `~/Documents/self-empl/fin/Тестовое PYTHON .pdf`. Всё, что не относится к заданию (Ozon, Playwright, frontend, k8s deploy, Redis), уже удалено — не возвращать.

## Задание (кратко, источник правды — PDF)
Микросервис принимает запросы на оплату, «обрабатывает» их через эмуляцию шлюза и уведомляет клиента webhook'ом.

**Payment**: client_id (FK), id (unique), amount (Decimal), currency (RUB|USD|EUR), description, metadata (JSON), status (pending|succeeded|failed), idempotency_key (unique), webhook_url, created_at, processed_at.

**Расширение к ТЗ (решение с пользователем):** вместо статического ключа — регистрация клиента и выдача API-ключа. `POST /api/v1/clients {name}` (без авторизации) → `{client_id, api_key}`; ключ показывается один раз, в БД только SHA-256 хеш (`clients`). `X-API-Key` определяет клиента. Идемпотентность — `UNIQUE (client_id, idempotency_key)`; `payments.request_hash` (sha256 канонического тела): тот же ключ + другое тело → 409, то же тело → вернуть существующий платёж.

**API** (платежи — под `X-API-Key` клиента):
- `POST /api/v1/payments` — заголовок `Idempotency-Key` обязателен; body: amount, currency, description, metadata, webhook_url; ответ `202 Accepted` {payment_id, status, created_at}.
- `GET /api/v1/payments/{payment_id}` — детали платежа.

**Брокер**: при создании платежа событие в очередь `payments.new`. Один consumer: получить сообщение → эмуляция обработки (2–5 с, 90% успех / 10% ошибка) → обновить статус в БД → отправить webhook → retry при ошибках отправки.

**Гарантии**: Outbox pattern (платёж и outbox-запись в одной транзакции; отдельный публикатор шлёт в брокер), идемпотентность по Idempotency-Key, DLQ для сообщений, не обработанных после 3 попыток (экспоненциальная задержка).

**Результат**: модели+миграции (`clients`, `payments`, `outbox`), 2 эндпоинта, consumer, outbox, retry×3 с экспонентой, DLQ, docker-compose (postgres, rabbitmq, api, consumer), README с запуском и примерами.

**Критерии оценки**: архитектура и чистота кода, корректный Outbox, работа с RabbitMQ (очереди, обменники, DLQ), идемпотентность, обработка ошибок и retry, рабочий Docker.

## Стек и команды
Python 3.13, uv, FastAPI, pydantic v2, SQLAlchemy 2 async + asyncpg, alembic, FastStream[rabbit], wireup, httpx, pytest (asyncio_mode=auto).
- `make install` · `make format` · `make python-lint` (ruff+mypy+pyright) · `make test-local` · `make docker-test`
- `make migrate` / `make revision m="msg"`
- API: `uvicorn app.fast_api_main:app`; consumer: `faststream run app.main:app`

## Структура шаблона (app/)
`core/` (config `EnvSecrets`, `containers.py` — единственное место регистрации DI, db, queue, logging) · `handlers/` (подписчики) · `views/` (роутеры) · `services/` `repos/` `models/` `schemas/` · `resources/` (исключения, exc_handlers, enums).

## Состояние
- Реализовано всё по ТЗ + админ-API (вариант A: статический `X-Admin-Key` из `ADMIN_API_KEY`, регистрация клиентов остаётся открытой; DLQ-статистика и redeliver сознательно не делались): клиенты/API-ключи, платежи, outbox-публикатор, consumer с retry×3 и DLQ, compose, README, 65 тестов, покрытие 99% (`make docker-test`). Дальше — только доработки.
- `.env` содержит значения — не печатать/не коммитить. Не git-репозиторий.

Правила — `.claude/rules/`, скилы — `.claude/skills/`.
