# Итерация 79 — Публичный UUID партии (KI-016)

**Дата:** 2026-12-06
**Статус:** ✅ завершена; версия не поднималась (изменения в `Unreleased`).
**Ветка:** `iter/79-public-uuid` от `main` @ `aae0845`.

## 1. Файлы (+/-)

**Созданы**
- `alembic/versions/b7c8d9e0f1a2_games_public_id.py` — `games.public_id
  UUID NOT NULL DEFAULT gen_random_uuid()` + UNIQUE.
- `tests/integration/game_refs.py` — `game_id_by_ref` (UUID → internal id)
  и `game_public_id` (internal id → UUID) для тестов.

**Изменены**
- `app/db/models.py` — `Game.public_id` + `uq_games_public_id`.
- `app/auth/access.py` — `normalize_game_ref`, `GameRef`,
  `get_accessible_game` принимает UUID/строку/legacy int.
- `app/api/v1/analyze.py` — `_persist` возвращает публичный UUID;
  `analysis_id` в ответе — UUID.
- `app/api/v1/games.py` — `GameListItem.id: str`, `GET /v1/games/{id}`
  принимает UUID/число, ответ отдаёт `public_id`.
- `app/api/v1/commentary.py`, `app/api/v1/chat.py` — `analysis_id: int | str`
  с валидатором; сервисы получают внутренний `game.id`.
- Frontend: `web/src/api.ts` (без `Number()`), `schemas.ts`, `types.ts`,
  `HistoryPage.test.tsx`, `schemas.test.ts`, `e2e/fixtures.ts`,
  `e2e/chat-context.spec.ts`.
- Тесты API/SSE/isolation/usage/llm_calls — переход на
  `game_id_by_ref`/`game_public_id`.
- `docs/KNOWN_ISSUES.md`, `docs/CHANGELOG.md`, `docs/development/RELEASES.md`,
  `README.md`, `docs/development/PROMPT_CURRENT.md`,
  `docs/development/ARCHITECTURE.md`, `docs/user_guide/USER_GUIDE.md`.

## 2. Покрытие

- `test_api_analyze`: `analysis_id` — валидный UUID, по нему находятся
  `games.id`, ходы и мотивы.
- `test_api_games`: детальная карточка и история отдают публичный UUID;
  `GET /v1/games/<uuid>` работает, legacy numeric — тоже.
- `test_api_commentary` / `test_api_chat` / `test_streaming`: `analysis_id`
  принимается строкой UUID; внутренние сервисы получают numeric id.
- `test_data_isolation`: списки партий сравниваются по публичным UUID;
  legacy numeric в URL остаётся доступен админу.
- Web: схемы принимают строковый `id`, история открывает
  `/analysis/<uuid>`, e2e-фикстуры обновлены.
- Итог: backend **1577 passed**, frontend **260 passed**, mocked e2e
  **72 passed, 2 skipped**.

## 3. Результаты

- `pytest -q`: **1577 passed, 17 skipped, 0 xfailed** (повторный полный
  прогон; первый дал 2 флейка benchmark/prune под внешней нагрузкой).
- `pnpm --dir web typecheck` — ✓; `pnpm --dir web test` — **260 passed**.
- `pnpm --dir web exec playwright test` — **72 passed, 2 skipped**.
- `alembic upgrade head` — `b7c8d9e0f1a2`; `alembic check` — без новых
  операций.
- `ruff` изменённых файлов — 0; `mypy app` — 0 (strict, 101 файл).

## 4. Smoke

1. `POST /v1/analyze` → `analysis_id` — UUID; `GET /v1/games/<uuid>` →
   та же партия.
2. `GET /v1/games` → `id` — UUID; `/analysis/<uuid>` открывается.
3. `POST /v1/commentary` с UUID и с legacy числом — оба работают.
4. `alembic upgrade head` применил миграцию на dev-БД; `alembic check`
   не видит расхождений модели и схемы. `downgrade` симметричен
   (drop constraint + column), но на живой БД не выполнялся.

## 5. Что не так

- Legacy числовой id остаётся принимаемым для старых ссылок/клиентов;
  полностью убрать его можно после срока deprecation.
- UUID исключает последовательный перебор, но не является секретом:
  доступ по-прежнему проверяется по владельцу (404 для чужих).
- Первый полный прогон дал 2 флейка (`deadline_benchmark`,
  `test_prune_export_jobs`) под внешней CPU-нагрузкой; повтор — зелёный.
  Это существующая категория timing/isolation-флейков, не связанная с
  UUID.
- Живой VPS-деплой не проверялся — T-123/KI-076 остаётся внешним блокером.

## 6. Новые KI

Нет. Закрыт KI-016. Сводка реестра: **79 записей — 10 Open / 69 Closed**.

## 7. Обоснование

- **Публичный UUID + внутренний id.** `games.id` остаётся быстрым
  целочисленным ключом для связей, а API больше не раскрывает
  последовательность; `public_id` генерируется БД (`gen_random_uuid`).
- **Обратная совместимость.** Все входные ссылки принимают и UUID, и
  legacy число через один нормализатор — старые ссылки и тесты не ломаются,
  миграция клиентов может быть постепенной.
- **Один резолвер доступа.** `get_accessible_game` — единственное место,
  где ссылка превращается в `Game`; проверка владельца и 404 для чужих
  остаются без изменений.
- **Тесты не знают о внутреннем id.** Общий `game_refs.py` инкапсулирует
  преобразование UUID → id только для очистки/прямых SQL-проверок.
