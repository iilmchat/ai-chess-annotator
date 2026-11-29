# STEP-02 — T-140, T-141 и релиз v1.5.0 (2026-11-29)

**Итерация:** 70 · **Статус:** ✅

## 1. Что сделано

1. T-140: `tests/fixtures/stub_llm.py`, `AUTH_AUTO_VERIFY_EMAILS` (prod-guard),
   CI job `e2e-real`, `web/e2e/chat.spec.ts`.
2. T-141: `app/scheduler.py` + compose `scheduler` (03:15/03:45/04:00,
   dry-run, webhook, heartbeat), тесты расписания.
3. T-123: зафиксирован KI-076 (нет VPS/SSH-доступа), задача `[~]`.
4. Релиз: версия 1.5.0, CHANGELOG `[1.5.0]`, RELEASES, тег/публикация.

## 2. Проверки

| Проверка | Результат |
| :--- | :--- |
| real E2E локально | auth/analyze/commentary/chat — 4 passed; history — 1 passed/1 skipped |
| `pytest tests/unit/test_scheduler.py` | 5 passed |
| `pytest -q` | 1537 passed, 17 skipped, 1 xfailed |
| `ruff`/`mypy` | 0 / 0 (99 файлов) |
| `pnpm test` / build | 251 passed / ✓ 11.92 s |

## 3. Файлы

`tests/fixtures/stub_llm.py`, `web/e2e/chat.spec.ts`, `.github/workflows/ci.yml`,
`app/config.py`, `app/api/v1/auth.py`, `app/scheduler.py`,
`docker-compose.prod.yml`, `tests/unit/test_scheduler.py`, `.env.example`.

## 4. Проблемы и отклонения

- T-123 заблокирован внешним доступом — KI-076, не «зелёный» фиктивно.
- KI-049 остаётся Open: нужен outbox, scheduler не решает lossless-потерю.
- Локальный full pytest потребовал очистки e2e-пользователей (KI-077).

## 5. Обоснование

Scheduler без docker.sock/root — минимальные привилегии и те же env/volumes.
Real E2E вынесен в отдельный job, чтобы mocked-прогон оставался быстрым.
Релиз включает только реально закрытые задачи; блокеры перечислены явно.

## 6. Что дальше

После доступа к VPS — T-123/KI-076; затем KI-063…KI-065, KI-075, KI-077;
параллельно — добучение v4-7B (T-104b).
