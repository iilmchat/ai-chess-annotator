# STEP-01 — Реализация надёжности API (2026-11-29)

**Итерация:** 68 · **Задачи:** KI-066…KI-070, T-137 · **Статус:** ✅

## 1. Что сделано

1. `/v1/live` и `/v1/ready` в `app/api/v1/health.py`; prod healthcheck → `/ready`.
2. Единый формат ошибок: обработчики 422 и HTTPException, эхо `X-Request-Id`, `/v1/ingest` на доменных ошибках, SPA-404 — JSON.
3. `app/api/idempotency.py`: `Idempotency-Key`, Redis `SET NX EX`, replay результатов 2xx, `Idempotent-Replayed: true`, fail-open.
4. `app/engine/budget.py` + прокидывание `deadline_ms` через `EngineService`/`EnginePool`; абсолютный потолок после acquiring service.
5. `app/logging_config.py`: JSON-логи structlog, уровень из `Settings.log_level`.
6. Метрики `engine.analyze.latency`, `engine.analyze.deadline_exceeded`; coverage gate в CI.

## 2. Проверки

| Проверка | Команда | Результат |
| :--- | :--- | :--- |
| ruff | `ruff check .` | `All checks passed!` |
| mypy | `mypy app` | 97 файлов, 0 ошибок |
| Новые unit | `pytest -q tests/unit/test_engine_budget.py tests/unit/test_idempotency.py tests/unit/test_logging_config.py` | 7 passed |
| Новые integration | `pytest -q tests/test_health.py tests/integration/test_error_i18n.py` | 11 passed |
| Benchmark | `pytest -q tests/integration/test_api_analyze_deadline_benchmark.py` | 200 plies / 7.3 с / 200 OK |

## 3. Файлы

`app/api/idempotency.py`, `app/engine/budget.py`, `app/logging_config.py` (новые);
`app/main.py`, `app/api/v1/health.py`, `app/api/v1/ingest.py`, `app/api/v1/analyze.py`,
`app/api/v1/games.py`, `app/engine/service.py`, `app/engine/pool.py`,
`app/observability.py`, `app/config.py`, `app/errors.py`, `app/i18n.py`, `app/web.py`,
`docker-compose.prod.yml`, `.github/workflows/ci.yml`, `.gitignore` + тесты.

## 4. Проблемы и отклонения

- Первая версия бюджета считала абсолютный deadline до `gather` → поздние
  позиции получали истёкший потолок и падали с 504. Исправлено
  расчётом потолка после получения движка из очереди.
- RFC 9457 не внедрён: формат `{"detail","code"}` сохранён для совместимости.
- Отклонений от RULES нет.

## 5. Обоснование решений

Идемпотентность — на уровне middleware, чтобы не дублировать ключ в трёх
роутерах и не списывать токены дважды; SSE исключён. Readiness отделён от
liveness, чтобы балансировщик реагировал на 503. Coverage gate — в CI, не в
`addopts`, чтобы локальные тесты не замедлялись.

## 6. Что дальше

Шаг 2: полный прогон `pytest -q`, измерение покрытия, документы и отчёт §2.18.
