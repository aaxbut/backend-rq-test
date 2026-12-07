---
paths:
  - "app/**/*.py"
  - "tests/**/*.py"
---

# Python-стиль (из pyproject.toml)

- Python 3.13: `type X = ...`, `X | None`, встроенные дженерики. Без `typing.Optional/List/Dict`.
- Одинарные кавычки (`quote-style = single`), строка ≤ 90 символов.
- Все функции полностью типизированы (`disallow_untyped_defs`, `disallow_any_generics`). Без голого `Any` без причины; `# type: ignore` только с кодом и пояснением (`warn_unused_ignores`).
- Сложность функции ≤ 6 (mccabe) — дробить на хелперы, а не добавлять `noqa`.
- Ruff-правила: нет `print` (T20, используем `logging`), нет закомментированного кода (ERA), `datetime` только tz-aware (DTZ), булевы аргументы — keyword-only (FBT), исключения: сообщение сначала в переменную (EM), без `raise` внутри `try` без нужды (TRY), `pathlib` вместо `os.path` (PTH), logging без f-строк (`logger.info('x %s', x)`, G).
- Async: не блокировать event loop (ASYNC) — файловый/синхронный IO выносить в `asyncio.to_thread`.
- Перед завершением правки: `make format && make python-lint`.
- Не добавлять `# noqa` и менять конфиг линтеров, чтобы «заглушить» ошибку, без явной просьбы.
