# Итерация 68 — API Reliability (KI-066…KI-070, T-137)

**Дата:** 2026-11-29
**Статус:** ✅ завершена — пробы, контракт ошибок, идемпотентность, бюджет
анализа, JSON-логи и coverage gate; отчёт по RULES §2.18 (7 разделов).
**Ветка:** `iter/68-api-reliability` (от `main` @ `ade75c1`).
**Коммиты:** `12eb61b` (решение по T-104b), `938d08b` (код/тесты),
`dbc5b97` (200-ply benchmark), docs-коммит.

**Исходное состояние.** Аудит best practices (итерация 67) зафиксировал
KI-066…KI-070 как открытые High-пробелы; T-137/KI-017 — незакрытый SLA на
длинных партиях. Решение Владельца по T-104b: сначала добучение, затем
пересмотр порога 7/10 (зафиксировано в `TODO.md`/KI-060).

---

## 1. Файлы (+/-)

### Новые

| Файл | Назначение |
| :--- | :--- |
| `app/api/idempotency.py` | ASGI-middleware идемпотентности: Redis SET NX EX, replay, `Idempotent-Replayed` |
| `app/engine/budget.py` | Чистый планировщик `plan_search_budget` (depth/movetime/deadline) |
| `app/logging_config.py` | Идемпотентная настройка structlog + JSONRenderer/ProcessorFormatter |
| `tests/unit/test_engine_budget.py` | 3 теста планировщика (0-бюджет, монотонность, минимумы) |
| `tests/unit/test_idempotency.py` | 3 теста middleware (replay, разные ключи, fail-open) |
| `tests/unit/test_logging_config.py` | 1 тест JSON-формата логов |
| `tests/integration/test_api_analyze_deadline_benchmark.py` | Бенчмарк 200 полуходов с `deadline_ms=30000` |
| `docs/development/reports/v1.5.0/ITERATION-68.md` | Этот отчёт |
| `docs/development/reports/iteration-68/STEP-00…02_*.md` | Пошаговые отчёты (RULES §12) |

### Изменённые

| Файл | Изменение |
| :--- | :--- |
| `app/api/v1/health.py` | `/live` и `/ready` (503 при неготовых зависимостях) |
| `app/main.py` | Обработчики `RequestValidationError`/`StarletteHTTPException`, эхо `X-Request-Id`, регистрация IdempotencyMiddleware, вызов `configure_logging` |
| `app/api/v1/ingest.py`, `app/errors.py`, `app/i18n.py` | Доменные ошибки админ-токена, новые коды/переводы |
| `app/web.py` | 404 SPA для API-путей — JSON `{"detail","code"}` |
| `app/engine/service.py`, `app/engine/pool.py` | `deadline_s`, поток бюджета через пул; потолок считается после получения движка |
| `app/api/v1/analyze.py`, `app/api/v1/games.py` | `deadline_ms`, `engine_wall_time_ms`, `budget_exceeded` |
| `app/observability.py` | Метрики `engine.analyze.latency` / `engine.analyze.deadline_exceeded` |
| `app/config.py`, `.env.example` (T-137 поле) | `analyze_deadline_ms`, настройки экспорта |
| `docker-compose.prod.yml` | Healthcheck → `/v1/ready` |
| `.github/workflows/ci.yml`, `.gitignore` | Coverage gate ≥80%, артефакт `coverage.xml` |
| `tests/integration/test_error_i18n.py`, `tests/test_health.py`, `tests/integration/test_api_analyze.py`, `tests/unit/test_engine_pool.py` | Новые проверки |
| `TODO.md`, `KNOWN_ISSUES.md`, `SPEC.md`, `CHANGELOG.md`, `README.md`, `RELEASES.md` | Статусы, контракт, журнал |

**Не трогались:** схема БД (миграций нет), `web/`, стек зависимостей.

---

## 2. Покрытие

| Слой | Тест | Проверено |
| :--- | :--- | :--- |
| Unit | `test_engine_budget.py` (3) | `deadline_ms=0` = профиль; монотонное убывание movetime/depth; минимумы при исчерпании |
| Unit | `test_idempotency.py` (3) | replay того же ключа, разные ключи/отсутствие заголовка, fail-open при падении Redis |
| Unit | `test_logging_config.py` (1) | JSON-строка с `event`/`level`/полями |
| Integration | `test_health.py` (+2) | `/live` = 200; `/ready` = 200 или 503 с компонентами |
| Integration | `test_error_i18n.py` (+2) | 422 → `validation_error`; 404 → `not_found` + `X-Trace-Id` |
| Integration | `test_api_analyze.py` (+2) | `deadline_ms` в ответе; `-1` → 422 `validation_error` |
| Integration | `test_api_analyze_deadline_benchmark.py` (1) | 200 полуходов, 30 с бюджет → 7.3 с, `budget_exceeded=false` |

Новых тестов: **14**. Покрытие `app/`: **90%** (7809 строк / 743 непокрытых).

---

## 3. Результаты

**Build:** 0 ошибок / 0 предупреждений (Python).
**Tests:** 1511 passed, 17 skipped, 1 xfailed, 7 warnings (115.57 с, exit 0).

| Проверка | Команда | Результат |
| :--- | :--- | :--- |
| Полная сюита | `pytest -q` | `1511 passed, 17 skipped, 1 xfailed, 7 warnings` |
| Линтер | `ruff check .` | `All checks passed!` |
| Типы | `mypy app` | `Success: no issues found in 97 source files` |
| Покрытие | `pytest -q --cov=app --cov-report=term` | `TOTAL 7809 743 90%` |
| Схема | `alembic check` | миграций нет |
| Benchmark T-137 | `test_api_analyze_deadline_benchmark` | 200 plies, 30 000 мс бюджет → 7 283 мс |

**Миграции.** Схема не менялась: `deadline_ms` — поле запроса/настройка,
идемпотентность — ключи Redis, логи — конфигурация процесса.

---

## 4. Smoke

```text
GET /v1/live  → 200 {"status":"ok","components":{}}
GET /v1/ready → 200 {"status":"ok"} или 503 {"code":"not_ready","components":{...}}
POST /auth/login {} → 422 {"detail":"...","code":"validation_error"} + X-Trace-Id
GET /v1/definitely-missing → 404 {"detail":"Not Found","code":"not_found"}

POST /v1/analyze с заголовком Idempotency-Key=op-1 (дважды):
  первый  → 200 {"calls":1}
  второй  → 200 {"calls":1}, Idempotent-Replayed: true

POST /v1/analyze {"pgn": <200 plies>, "level":"club", "deadline_ms":30000}
  → 200, moves_analyzed=200, engine_wall_time_ms≈7100, budget_exceeded=false
```

---

## 5. Что не так

- KI-063/064/065 (SafeHttpClient, XFF, prod-секреты) и KI-071…KI-074
  (Zod, a11y, timeouts, дрейф документации) остаются открытыми — итерация 69.
- RFC 9457 `problem+json` сознательно не внедрён: смена Content-Type сломала
  бы существующих клиентов `web/src/api.ts`; сохранён формат `{"detail","code"}`.
- Порог покрытия для `web/src` (≥60%) не введён — KI-074.
- Uvicorn access-логи остаются текстовыми без `--log-config`; JSON пишут
  structlog и stdlib-root (достаточно для LLMOps-логов приложения).
- `X-Request-Id` пока не эхо-возвращается middleware 429/503 (только
  обработчиками исключений); это улучшение KI-074.
- T-104b: по решению Владельца — добучение v4-7B, пересмотр 7/10 только
  после повторного eval на 30–50 партиях; LM Link offline (T-123).

---

## 6. Новые KI

Новых нет: KI-066…KI-070 и KI-017 закрыты; KI-063…KI-065, KI-071…KI-074
остаются Open. Итог реестра: **74 записи — 29 Open / 45 Closed**.

---

## 7. Обоснование

- **Потолок поиска после acquired service.** Первая версия считала абсолютный
  `deadline_s` для всех волн заранее: поздние позиции получали уже истёкший
  потолок и падали с 504. Теперь `deadline_after_ms` превращается в абсолютное
  время **после** получения движка из очереди — бюджет поздних волн не съедается
  ожиданием.
- **Идемпотентность до TokenBudget.** Middleware стоит после rate limiting,
  но до CORS/Trace, поэтому replay не списывает токены повторно и всё равно
  получает `X-Trace-Id`. SSE-маршруты исключены: stream нельзя буферизовать.
- **Единый формат без смены Content-Type.** Клиент уже ждёт строку `detail`;
  перевод 422 в RFC 9457 был бы ломающим изменением ради «чистоты» стандарта.
- **Coverage gate в CI, не в `addopts`.** Локальные `pytest -q` не замедляются
  и не пишут `.coverage`; CI проверяет порог 80% при фактических 90%.
- **Liveness ≠ readiness.** `/v1/health` оставлен 200 ради обратной
  совместимости; новый `/v1/ready` даёт оркестратору честный 503.
