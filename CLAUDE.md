# Тестовое: асинхронный сервис процессинга платежей

Репозиторий — шаблон (FastAPI + FastStream/RabbitMQ + SQLAlchemy async + wireup DI) под тестовое задание из `~/Documents/self-empl/fin/Тестовое PYTHON .pdf`. Всё, что не относится к заданию (Ozon, Playwright, frontend, k8s deploy, Redis), уже удалено — не возвращать.

## Задание (кратко, источник правды — PDF)
Микросервис принимает запросы на оплату, «обрабатывает» их через эмуляцию шлюза и уведомляет клиента webhook'ом.

**Payment**: id (unique), amount (Decimal), currency (RUB|USD|EUR), description, metadata (JSON), status (pending|succeeded|failed), idempotency_key (unique), webhook_url, created_at, processed_at.

**API** (всё под `X-API-Key`, статический ключ из конфига):
- `POST /api/v1/payments` — заголовок `Idempotency-Key` обязателен; body: amount, currency, description, metadata, webhook_url; ответ `202 Accepted` {payment_id, status, created_at}.
- `GET /api/v1/payments/{payment_id}` — детали платежа.

**Брокер**: при создании платежа событие в очередь `payments.new`. Один consumer: получить сообщение → эмуляция обработки (2–5 с, 90% успех / 10% ошибка) → обновить статус в БД → отправить webhook → retry при ошибках отправки.

**Гарантии**: Outbox pattern (платёж и outbox-запись в одной транзакции; отдельный публикатор шлёт в брокер), идемпотентность по Idempotency-Key, DLQ для сообщений, не обработанных после 3 попыток (экспоненциальная задержка).

**Результат**: модели+миграции (`payments`, `outbox`), 2 эндпоинта, consumer, outbox, retry×3 с экспонентой, DLQ, docker-compose (postgres, rabbitmq, api, consumer), README с запуском и примерами.

**Критерии оценки**: архитектура и чистота кода, корректный Outbox, работа с RabbitMQ (очереди, обменники, DLQ), идемпотентность, обработка ошибок и retry, рабочий Docker.

## Стек и команды
Python 3.13, uv, FastAPI, pydantic v2, SQLAlchemy 2 async + asyncpg, alembic, FastStream[rabbit], wireup, httpx, pytest (asyncio_mode=auto).
- `make install` · `make format` · `make python-lint` (ruff+mypy+pyright) · `make test-local` · `make docker-test`
- `make migrate` / `make revision m="msg"`
- API: `uvicorn app.fast_api_main:app`; consumer: `faststream run app.main:app`

## Структура шаблона (app/)
`core/` (config `EnvSecrets`, `containers.py` — единственное место регистрации DI, db, queue, logging) · `handlers/` (подписчики) · `views/` (роутеры) · `services/` `repos/` `models/` `schemas/` (+`base.py` базовые классы) · `resources/` (исключения, exc_handlers, enums).

## Состояние шаблона (проверять перед работой)
- Payments-кода ещё нет: `handlers/`, `views/`, `services/`, `repos/` пусты, `tests/` пуст; в `containers.py` зарегистрированы только инфраструктурные зависимости.
- `uv.lock` устарел после удаления playwright/types-redis — выполнить `uv lock`.
- Креды RabbitMQ в `.env_example`/config названы `parse_worker`/`parse-worker` (наследие шаблона) — можно переименовать вместе с `.env`.
- `README.md` пуст — его надо написать (требование задания).
- `.env` содержит значения — не печатать/не коммитить. Не git-репозиторий.

Правила — `.claude/rules/`, скилы — `.claude/skills/`.
