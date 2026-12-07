---
paths:
  - "app/**/*.py"
  - "alembic/**/*.py"
---

# Доменные правила: платежи

- **Деньги** — `Decimal` / `Numeric(18, 2)`, никогда float. Валюта — enum (RUB, USD, EUR). Статус — enum (pending, succeeded, failed). В Pydantic: `amount > 0`.
- **Идемпотентность**: `idempotency_key` — UNIQUE в БД. Повторный POST с тем же ключом возвращает существующий платёж (202 и те же данные), без новой записи и без нового outbox-события. Гонку решать через `INSERT ... ON CONFLICT`/ловлю `IntegrityError`, а не check-then-insert.
- **Outbox**: платёж и запись в `outbox` создаются в **одной транзакции**. Публикация в брокер — отдельным фоновым процессом/таском (poll `FOR UPDATE SKIP LOCKED`, пометка `published_at` после подтверждённой публикации). API напрямую в брокер не публикует.
- **Consumer**: один обработчик на `payments.new`; идемпотентен (если платёж уже не pending — ack и выход); эмуляция 2–5 с (`asyncio.sleep`, не блокирующий sleep), 90/10 успех/ошибка; статус и `processed_at` обновлять до отправки webhook.
- **Webhook**: httpx с таймаутом; retry ровно 3 попытки, экспоненциальная задержка (напр. 1→2→4 с); после исчерпания — в DLQ.
- **RabbitMQ**: явный exchange + очередь `payments.new` с `x-dead-letter-exchange` → DLQ-очередь (`payments.dlq`); durable, persistent сообщения, ручной ack/nack (не терять сообщения при падении).
- **Auth**: статический `X-API-Key` из `EnvSecrets` — FastAPI-зависимость на роутере; сравнение через `secrets.compare_digest`; 401 при неверном/отсутствующем.
- Ошибки API — через `resources/exc_handlers.py`, коды: 401 auth, 404 нет платежа, 422 валидация (в т.ч. нет Idempotency-Key).
- Сессии БД: асинхронные, транзакция на use-case; не делать сетевые вызовы (webhook) внутри открытой транзакции.
