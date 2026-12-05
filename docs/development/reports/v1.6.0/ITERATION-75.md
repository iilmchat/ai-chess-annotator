# Итерация 75 — Low-KI батч (KI-007, KI-010, KI-012)

**Дата:** 2026-12-05
**Статус:** ✅ завершена; версия не поднималась (изменения в `Unreleased`).
**Ветка:** `iter/75-low-ki-batch` от `main` @ `519bc2c`.

## 1. Файлы (+/-)

**Созданы**
- `tests/unit/test_schema_metadata.py` — 12 unit-тестов метаданных схемы
  без PostgreSQL (перенесены из `tests/test_models.py`).
- `tests/integration/test_schema_db.py` — ORM-тест на живой БД
  (server_default + каскадное удаление).

**Перемещены / удалены**
- `tests/test_health.py` → `tests/integration/test_health.py`.
- `tests/test_models.py` → разделён на два файла выше (удалён).

**Изменены**
- `app/ingestion/parser.py` — `_ensure_movetext_fully_understood`:
  проверка покрытия movetext-а токенами `MOVETEXT_REGEX` + номерами
  ходов + `+`/`#`; обновлён docstring ограничений.
- `tests/unit/test_ingestion.py` — снят `xfail`, добавлены 7
  parametrized-кейсов легального movetext-а.
- `docs/KNOWN_ISSUES.md` (KI-007/010/012 → Closed, счётчики 17/62),
  `docs/CHANGELOG.md`, `docs/development/RELEASES.md`, `README.md`,
  `docs/README.md`, `docs/development/PROMPT_CURRENT.md`.

## 2. Покрытие

- **KI-012:** неизвестный токен (`2. Zz9`) → `InvalidPgnError` с именем
  токена; легальные формы не отвергаются: комментарии `{...}` и `;`,
  вариант `(1. d4 d5)`, `1.e4`, NAG `$1`, результаты `1-0`/`1/2-1/2`,
  `]` внутри значения заголовка, суффиксы `+`/`#` у SAN.
- **KI-010:** unit-метаданные (12) отделены от DB-теста (1); healthcheck
  перенесён в integration.
- Итог: +8 тестов к счёту (7 новых + снятый xfail), всего
  **1568 passed**.

## 3. Результаты

- `pytest -q`: **1568 passed, 17 skipped, 0 xfailed**.
- Целевые: `test_ingestion.py` + `test_schema_metadata.py` +
  `test_schema_db.py` + `test_health.py` — **58 passed**.
- `ruff check` изменённых файлов — 0.
- `mypy app` — 0 (strict, 100 файлов).
- Frontend не менялся: 260 passed, coverage 72.86%.

## 4. Smoke

1. `parse_pgn("1. e4 e5 2. Zz9 *")` → `InvalidPgnError`, а не партия из
   двух ходов.
2. `parse_pgn` на `tests/fixtures/example.pgn` (53 полухода, шахи `+`)
   и `test_game.pgn` по-прежнему проходит.
3. `pytest` больше не печатает `XFAIL` для ingestion — маркер снят.
4. `tests/` в корне содержит только `conftest.py` и `__init__.py`.

## 5. Что не так

- **KI-004:** обновить `redis-py` нельзя — нет сети до PyPI; в 5.3.1
  `Redis.from_url` всё ещё без аннотаций, узкий `type: ignore` остаётся.
- **KI-001/002/003/005/006/013/042/052/056/059** остаются открытыми:
  внешняя инфраструктура (порты, Stockfish, Stripe, VPS) или крупная
  отдельная работа (TCP-транспорт, партиционирование, удаление bcrypt).
- Валидатор movetext-а намеренно строгий: экзотические расширения
  (`e.p.`, нестандартные аннотации вне комментариев) теперь отвергаются.
- Полный прогон шёл дольше обычного из-за внешней CPU-нагрузки на машине
  (чужие процессы), к изменениям отношения не имеет.

## 6. Новые KI

Нет. Закрыты KI-007, KI-010, KI-012. Сводка реестра:
**79 записей — 17 Open / 62 Closed**.

## 7. Обоснование

- **KI-012 — явная ошибка лучше тихой потери данных.** Ingest не должен
  анализировать укороченную партию; проверка покрытия movetext-а ловит
  именно тот случай, который `python-chess` проглатывает, и не требует
  собственного PGN-парсера.
- **Суффиксы `+`/`#` вынесены в «промежутки».** `MOVETEXT_REGEX` не
  включает шах/мат в SAN, поэтому без этого валидные партии отвергались
  бы; parametrized-тесты фиксируют основные легальные формы.
- **KI-010 — разделение по уровню, а не механический перенос.**
  Метаданные не требуют БД, поэтому они в `tests/unit/` и выполняются
  всегда; ORM-тест остаётся в `integration/` и скипается без PostgreSQL.
- **KI-007 — сверка вместо правки.** README уже соответствует
  `web/package.json`; KI был историческим, поэтому закрыт с evidence,
  без изменения продукта.
