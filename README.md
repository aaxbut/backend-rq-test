# Payments Service

Асинхронный сервис процессинга платежей: принимает запросы на оплату, обрабатывает их через эмулируемый платёжный шлюз и уведомляет клиента webhook'ом.

**Стек:** FastAPI + Pydantic v2, SQLAlchemy 2.0 (async) + PostgreSQL, RabbitMQ (FastStream), Alembic, wireup (DI), Docker Compose.

## Как это работает

```
client ──POST /payments──▶ API ──┬─▶ payments  ┐ одна транзакция
                                 └─▶ outbox    ┘
                                        │ (poll, FOR UPDATE SKIP LOCKED)
                                        ▼
                              outbox publisher ──▶ exchange `payments` ──▶ queue `payments.new`
                                                                                  │
                                              consumer: gateway (2–5 с, 90% успех) │
                                              → статус в БД → webhook (3 попытки) ◀┘
                                                                                  │ не удалось
                                                              `payments.dlx` ──▶ queue `payments.dlq`
```

- **API не обращается к RabbitMQ.** Платёж и событие пишутся в БД одной транзакцией (Outbox), поэтому событие не теряется, даже если брокер недоступен.
- **Outbox-публикатор** работает фоновой задачей внутри процесса consumer. Гарантия — *at-least-once*; несколько экземпляров безопасны благодаря `SKIP LOCKED`.
- **Consumer** обрабатывает платёж: эмуляция шлюза (2–5 с, 90% `succeeded` / 10% `failed`), обновление статуса (атомарный `pending → …`), отправка webhook.
- **Retry:** 3 попытки, задержка `1 с → 2 с` (экспонента). После третьей неудачи сообщение отклоняется без requeue и попадает в **DLQ** `payments.dlq`.

## Запуск

```bash
docker compose up --build
```

Поднимаются `postgres`, `rabbitmq`, `api` (применяет миграции при старте) и `consumer`.

| Что | Адрес |
|---|---|
| API | http://localhost:8000 (Swagger: `/docs`) |
| RabbitMQ UI | http://localhost:15672 (`payments` / `payments`, vhost `payments`) |

Настройки — в `.env` (образец: `.env_example`).

## Аутентификация

Сервис выдаёт API-ключи клиентам (расширение к ТЗ: вместо одного статического ключа).

1. `POST /api/v1/clients` (без авторизации) возвращает `api_key` — **показывается один раз**; в БД хранится только SHA-256 хеш.
2. Остальные запросы — с заголовком `X-API-Key`.
3. Идемпотентность действует **в пределах клиента**: `UNIQUE (client_id, idempotency_key)`.

## Примеры

```bash
# 1. Регистрация клиента
curl -s -X POST localhost:8000/api/v1/clients \
  -H 'Content-Type: application/json' -d '{"name": "acme"}'
# {"client_id": "...", "name": "acme", "api_key": "pk_...", "created_at": "..."}

export API_KEY=pk_...

# 2. Создание платежа (202 Accepted)
curl -s -X POST localhost:8000/api/v1/payments \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $API_KEY" \
  -H 'Idempotency-Key: order-1001' \
  -d '{
        "amount": "199.90",
        "currency": "RUB",
        "description": "Order #1001",
        "metadata": {"order_id": 1001},
        "webhook_url": "https://example.com/webhook"
      }'
# {"payment_id": "<uuid>", "status": "pending", "created_at": "..."}

# 3. Повтор с тем же Idempotency-Key и телом — тот же payment_id, дубля нет
# 4. Тот же ключ, но другое тело — 409 Conflict

# 5. Получение платежа
curl -s localhost:8000/api/v1/payments/<payment_id> -H "X-API-Key: $API_KEY"
```

### Коды ответов

| Код | Когда |
|---|---|
| 202 | платёж принят (в том числе безопасный повтор) |
| 401 | нет или неверный `X-API-Key` |
| 404 | платёж не найден (или принадлежит другому клиенту) |
| 409 | `Idempotency-Key` уже использован с другим телом запроса |
| 422 | ошибка валидации (нет `Idempotency-Key`, сумма ≤ 0, неизвестная валюта, …) |

### Webhook

После обработки на `webhook_url` уходит `POST` с JSON платежа (`payment_id`, `status` = `succeeded`|`failed`, `amount`, `currency`, `metadata`, `processed_at`, …). Успех — любой ответ 2xx. Остальные исходы:

| Ответ приёмника | Что делает сервис |
|---|---|
| `5xx` (в т.ч. 502/503/504), `408`, `429`, сетевая ошибка или тайм-аут | временный отказ — повтор (до 3 попыток, паузы 1 с → 2 с), затем DLQ |
| другие `4xx` (400, 401, 403, 404, 410, 422…) и `3xx` | окончательный отказ — без повторов сразу в DLQ (редиректы не выполняются) |

## Админ-API

Защищён статическим токеном `ADMIN_API_KEY` (заголовок `X-Admin-Key`, значение из `.env`). Если переменная пуста, админ-API отключён (всегда 401). Ключи клиентов админский доступ не дают.

| Метод и путь | Что делает |
|---|---|
| `GET /api/v1/admin/clients?limit&offset` | список клиентов (только префикс ключа, не сам ключ) |
| `POST /api/v1/admin/clients/{id}/deactivate` · `/activate` | блокировка и разблокировка клиента (заблокированный получает 401) |
| `POST /api/v1/admin/clients/{id}/rotate-key` | новый ключ (показывается один раз), старый перестаёт работать |
| `GET /api/v1/admin/payments` | платежи всех клиентов; фильтры `client_id`, `status`, `created_from`, `created_to`; `limit` (1–100), `offset` |
| `GET /api/v1/admin/outbox` | сколько событий ещё не опубликовано и возраст самого старого — признак зависшего публикатора |

```bash
export ADMIN_KEY=...   # ADMIN_API_KEY из .env
curl -s localhost:8000/api/v1/admin/clients -H "X-Admin-Key: $ADMIN_KEY"
curl -s "localhost:8000/api/v1/admin/payments?status=failed&limit=10" -H "X-Admin-Key: $ADMIN_KEY"
```

## Модель данных

- `clients` — клиенты и хеши их ключей.
- `payments` — платежи; `amount NUMERIC(18,2)`, `currency` ∈ {RUB, USD, EUR}, `status` ∈ {pending, succeeded, failed}, `UNIQUE (client_id, idempotency_key)`, `request_hash` (отпечаток тела запроса).
- `outbox` — события для публикации (`published_at IS NULL` — ещё не отправлено).

## Тесты и линтеры

```bash
make docker-test     # pytest в контейнере (postgres + миграции), 84 теста
make python-lint     # ruff + mypy + pyright
```

## Проверка DLQ вручную

Укажите `webhook_url`, который не отвечает (например, `http://localhost:9/x`): в логах consumer появятся три попытки (`Retry in 1.0s`, `Retry in 2.0s`). Если приёмник отвечает окончательным отказом (например, 404), попытка будет одна. В обоих случаях сообщение окажется в очереди `payments.dlq` (RabbitMQ UI → vhost `payments` → Queues).

## Решения и допущения

- **Деньги — `Decimal` / `NUMERIC(18,2)`**, как в ТЗ. Альтернатива — целые «minor units» (копейки); для RUB/USD/EUR (2 знака) оба подхода эквивалентны.
- **Идемпотентность:** повтор с тем же телом возвращает исходный платёж; другое тело — 409. Сумма сравнивается нормализованно (`10.5` = `10.50`). Гонка параллельных запросов решается на уровне БД (`INSERT … ON CONFLICT DO NOTHING`).
- **Доставка webhook — at-least-once.** При повторной доставке сообщения (например, после сбоя consumer) платёж повторно не обрабатывается, но webhook может уйти ещё раз; получателю стоит дедуплицировать по `payment_id`.
- **Классификация ошибок webhook:** повторяются только `5xx`, `408`, `429` и сетевые сбои; остальные `4xx` (приёмник отказал окончательно) сразу попадают в DLQ без пауз.
- **Retry выполняется внутри consumer** (с блокировкой обработчика на время пауз, максимум ~3 с); для высокой нагрузки можно заменить на delayed-очередь с TTL.
- **Регистрация клиентов открыта** — иначе негде получить первый ключ. В продакшене её нужно закрыть (под админ-токен или во внутреннюю сеть). Админ-API использует один общий токен: без аудита и ролей.
- **Webhook не подписывается.** Следующий шаг — HMAC-подпись секретом клиента.
- Статус `failed` отражает отказ шлюза (10%), а не сбой доставки webhook: недоставленный webhook уходит в DLQ, статус платежа остаётся финальным.
