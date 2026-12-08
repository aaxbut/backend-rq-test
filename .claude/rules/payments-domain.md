---
paths:
  - "app/**/*.py"
  - "alembic/**/*.py"
---

# Доменные правила: платежи

- **Деньги** — `Decimal` / `Numeric(18, 2)`, никогда float. Валюта — enum (RUB, USD, EUR). Статус — enum (pending, succeeded, failed). В Pydantic: `amount > 0`.
- **Идемпотентность**: UNIQUE `(client_id, idempotency_key)` в БД — ключ уникален в пределах клиента. Повтор с тем же ключом и тем же `request_hash` возвращает существующий платёж (202), без новой записи и outbox-события; с другим телом — 409. Гонку решать через `INSERT ... ON CONFLICT`/ловлю `IntegrityError`, а не check-then-insert.
- **Outbox**: платёж и запись в `outbox` создаются в **одной транзакции**. Публикация в брокер — отдельным фоновым процессом/таском (poll `FOR UPDATE SKIP LOCKED`, пометка `published_at` после подтверждённой публикации). API напрямую в брокер не публикует.
- **Consumer**: один обработчик на `payments.new`; идемпотентен (если платёж уже не pending — ack и выход); эмуляция 2–5 с (`asyncio.sleep`, не блокирующий sleep), 90/10 успех/ошибка; статус и `processed_at` обновлять до отправки webhook.
- **Webhook**: httpx с таймаутом; retry ровно 3 попытки, экспоненциальная задержка (1→2 с); после исчерпания — в DLQ. Повторяем только `5xx`, `408`, `429` и сетевые сбои; прочие `4xx`/`3xx` — окончательный отказ, сразу в DLQ (`WebhookDeliveryError.retryable`).
- **RabbitMQ**: явный exchange + очередь `payments.new` с `x-dead-letter-exchange` → DLQ-очередь (`payments.dlq`); durable, persistent сообщения, ручной ack/nack (не терять сообщения при падении).
- **Auth/клиенты**: `POST /api/v1/clients` создаёт клиента, ключ = `secrets.token_urlsafe(32)` (с префиксом), отдаётся один раз; хранится sha256-хеш + короткий префикс. Аутентификация: хеш `X-API-Key` → поиск клиента (`is_active`), 401 иначе. Сравнение хешей через `secrets.compare_digest`. Ключ не логировать.
- Ошибки API — через `resources/exc_handlers.py`, коды: 401 auth, 404 нет платежа, 422 валидация (в т.ч. нет Idempotency-Key).
- Сессии БД: асинхронные, транзакция на use-case; не делать сетевые вызовы (webhook) внутри открытой транзакции.
- **Админ-API** (`/api/v1/admin/*`): токен `ADMIN_API_KEY` в `X-Admin-Key`, сравнение через `compare_digest`; пустой токен = админка выключена. Ключ клиента не даёт админ-доступа. Списки — пагинация limit 1..100. Ключи клиентов в админ-ответах не показывать (только префикс; новый ключ — только при rotate-key).
