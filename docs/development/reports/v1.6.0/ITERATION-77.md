# Итерация 77 — Атомарный rate limit (KI-015)

**Дата:** 2026-12-06
**Статус:** ✅ завершена; версия не поднималась (изменения в `Unreleased`).
**Ветка:** `iter/77-rate-limit` от `main` @ `5171b62`.

## 1. Файлы (+/-)

**Изменены**
- `app/api/ratelimit.py` — один `EVAL` Lua-скрипта `INCR`+`TTL` вместо
  `INCR`/`EXPIRE`; лечение ключа без TTL; `reset_after_s` из фактического
  TTL; параметр `fail_closed` (503 `rate_limit_unavailable`).
- `app/config.py` — `rate_limit_fail_closed: bool = False`.
- `app/main.py` — передача `fail_closed=cfg.rate_limit_fail_closed`.
- `tests/unit/test_rate_limit.py` — FakeRedis на `eval`, тесты атомарности,
  лечения TTL, фактического TTL и fail-closed.
- `.env.example` — `RATE_LIMIT_FAIL_CLOSED` с пояснением.
- `docs/KNOWN_ISSUES.md` (KI-015 → Closed, счётчики 15/64),
  `docs/CHANGELOG.md`, `docs/development/RELEASES.md`, `README.md`,
  `docs/development/PROMPT_CURRENT.md`.

## 2. Покрытие

- `test_limiter_counts_and_blocks_after_limit` — арифметика окна и TTL.
- `test_limiter_hit_is_a_single_atomic_call` — один EVAL на запрос,
  отдельного EXPIRE нет.
- `test_limiter_repairs_key_without_ttl` — ключ с `TTL=-1` получает окно
  заново и не блокирует навсегда.
- `test_limiter_reports_remaining_ttl` — `Retry-After` = фактический TTL.
- `test_middleware_fails_open_when_redis_is_down` — дефолтное поведение.
- `test_middleware_fails_closed_when_configured` — 503, код и Retry-After.
- Итог: 12 unit + 1 integration = **13 passed**; всего **1577 passed**.

## 3. Результаты

- `pytest -q`: **1577 passed, 17 skipped, 0 xfailed** (148 с).
- `ruff check` изменённых файлов — 0.
- `mypy app` — 0 (strict, 101 файл).
- Frontend не менялся: 260 passed, coverage 72.86%.

## 4. Smoke

1. Живой Redis: три запроса при `limit=2` → 200, 200, 429;
   `Retry-After` уменьшается по мере окна.
2. Ключ без TTL (эмуляция старого сбоя) после первого запроса получает
   TTL и больше не «залипает».
3. `RATE_LIMIT_FAIL_CLOSED=true` + недоступный Redis → 503
   `rate_limit_unavailable`, `Retry-After: 5`.
4. `RATE_LIMIT_FAIL_CLOSED=false` (дефолт) + недоступный Redis → запрос
   проходит, в лог пишется `rate_limit_unavailable`.

## 5. Что не так

- Fail-closed не имеет «бюджета пропуска N запросов»: при недоступном
  Redis защищённые ручки отвечают 503 до восстановления. Частичный
  пропуск снова открыл бы флуд.
- Lua-скрипт отправляется на каждый запрос (Redis кэширует по SHA);
  `EVALSHA`-оптимизация не даёт выигрыша при одном круге.
- Живой VPS-деплой не проверялся — T-123/KI-076 остаётся внешним блокером.

## 6. Новые KI

Нет. Закрыт KI-015. Сводка реестра: **79 записей — 15 Open / 64 Closed**.

## 7. Обоснование

- **Lua, а не pipeline.** `INCR` и `EXPIRE` должны быть одной атомарной
  операцией; pipeline останавливается на границе транзакции, а Lua
  гарантирует и TTL, и лечение старых ключей.
- **TTL из ответа.** Клиенту полезен фактический остаток окна; при
  фиксированном значении `Retry-After` завышался.
- **Fail-open по умолчанию, fail-closed по флагу.** Доступность анализа
  остаётся приоритетом, но для SLA-сценариев есть явный переключатель без
  изменения кода.
- **Тесты на политику, а не на реализацию.** FakeRedis реализует контракт
  `eval`, поэтому тесты проверяют наблюдаемое поведение (TTL, 429/503), а
  не последовательность команд.
