---
paths:
  - "tests/**/*.py"
---

# Тесты

- pytest, `asyncio_mode=auto` (без `@pytest.mark.asyncio`), session-scoped event loop, **таймаут 5 с на тест** — никаких реальных походов в сеть; мокать httpx (webhook) и брокер (FastStream `TestRabbitBroker`).
- Данные — через `polyfactory`/`faker`.
- Файлы `tests/**/test_*.py`; докстринги не обязательны (D10 отключён).
- Ключевые сценарии: идемпотентность, 401/404/422, outbox в одной транзакции, consumer, retry→DLQ.
- Запуск: `make test-local` (быстро) или `make docker-test` (с Postgres/Redis и миграциями); один файл — `TEST_PATH=tests/test_x.py make docker-test`.
- Падающий тест не «лечить» ослаблением ассертов или удалением — искать причину.
