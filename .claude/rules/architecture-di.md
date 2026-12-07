---
paths:
  - "app/**/*.py"
---

# Архитектура и DI (wireup)

- Зависимости регистрируются **только** в `app/core/containers.py` (`@injectable` фабрика + добавление в `create_async_container(injectables=[...])`). Новая зависимость, которой нет в списке, упадёт в рантайме.
- Получение зависимостей в хендлерах: `@inject_from_container(container, hide_annotated_names=True)` + `Injected[T]`. Не создавать сервисы/клиенты вручную внутри хендлеров.
- Слои: view/handler → service → repo → model. Хендлеры и вью не ходят в SQLAlchemy напрямую; бизнес-логика — в `services/`, запросы — в `repos/`.
- Хранилища/внешние клиенты (webhook-отправитель, шлюз) скрывать за Protocol — упрощает подмену в тестах.
- Конфиг — только через `EnvSecrets`; новые переменные добавлять и в `.env_example`, и в `deploy/*.yaml` (secret/env), без дефолтов-секретов.
- Имена exchange/очередей — из `EnvSecrets`, не строковыми литералами.
- Обработчик очереди идемпотентен: сообщение может прийти повторно.
