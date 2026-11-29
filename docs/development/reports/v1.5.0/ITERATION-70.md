# Итерация 70 — Release Hardening (KI-074, T-135, T-136, T-140, T-141)

**Дата:** 2026-11-29
**Статус:** ✅ завершена; выпуск **v1.6.0**.
**Ветка:** `iter/70-release-hardening` (от `main` @ `90a094a`).

---

## 1. Файлы (+/-)

**KI-074:** `web/e2e/a11y.spec.ts`, 13 тестовых файлов страниц/компонентов,
`web/vite.config.ts` (порог 60%), `app/tracing.py` (+`X-Request-Id`),
`tests/integration/test_tracing.py`; docs: `PROMPT_CURRENT.md`,
`ARCHITECTURE.md`, `USER_GUIDE.md`, `README.md`.

**T-135:** `app/commentary/semantic.py`, `tests/unit/test_semantic_attribution.py`,
`tests/integration/test_commentary_semantic.py`.

**T-136:** `app/motifs/benchmark.py`, `scripts/benchmark_motifs.py`,
`tests/fixtures/motif_benchmark.json`, `tests/unit/test_motif_benchmark.py`,
`reports/MOTIF_BENCHMARK.md`, `reports/motif_benchmark_results.json`.

**T-140:** `tests/fixtures/stub_llm.py`, `web/e2e/chat.spec.ts`,
`.github/workflows/ci.yml` (job `e2e-real`), `app/config.py`,
`app/api/v1/auth.py`, `.env.example`.

**T-141:** `app/scheduler.py`, `docker-compose.prod.yml`, `tests/unit/test_scheduler.py`,
`.env.example`.

**Релиз:** версия 1.5.0 в `pyproject.toml`, `app/__init__.py`,
`web/package.json`; `CHANGELOG.md` (`[1.6.0]`), `RELEASES.md`, этот отчёт.

---

## 2. Покрытие

- KI-074: 97 новых тестов (13 файлов), axe-скан 2 экрана × 2 проекта,
  тест X-Request-Id на 429.
- T-135: 10 unit (включая FP на 5 замороженных партиях) + 3 integration.
- T-136: 5 unit (fixture schema + precision/recall).
- T-140: 1 real-only Playwright сценарий; локально 4 сценария + history.
- T-141: 5 unit-тестов расписания.
- Всего backend: **1541 passed** в CI (локально 1537), frontend: **251 passed**.

---

## 3. Результаты

| Проверка | Результат |
| :--- | :--- |
| `ruff check .` / `mypy app` | 0 / 0 (99 файлов) |
| `pytest -q` | 1537 passed, 17 skipped, 1 xfailed |
| `pnpm typecheck` / `build` | 0 / ✓ 11.92 s |
| `pnpm test` / coverage | 251 passed / 71.74% (порог 60%) |
| mocked E2E | 68 passed |
| real E2E (локально) | 4 passed + history 1 passed/1 skipped |
| motif benchmark | `hanging_piece` 100/100, `fork` 100/100, FP=0 |
| `alembic check` | дрейфа нет |

---

## 4. Smoke

```text
GET /v1/... (любой ответ с X-Request-Id) → заголовок эхо, включая 429.
T-135: «На 2-м ходу была вилка» при отсутствии fork → retry/вырезание.
T-136: python scripts/benchmark_motifs.py --check → exit 0.
T-140: stub_llm + uvicorn + Playwright E2E_REAL_BACKEND=1 → auth/analyze/
  commentary/chat/history.
T-141: python -m app.scheduler (dry-run) → 03:15/03:45/04:00 расписание.
```

---

## 5. Что не так

- **T-123/KI-076:** нет VPS/SSH-доступа — облачный деплой не выполнен.
- **KI-049:** outbox для lossless `usage_daily` не сделан (cron и upsert есть).
- **KI-075:** react-chessboard squares без aria-label; axe исключает `.board-wrap`.
- **KI-077:** admin-export тесты зависят от глобальной таблицы `edits`;
  локальный real E2E требует очистки (CI на чистой БД не затронут).
- KI-063…KI-065 (SafeHttpClient/XFF/prod-секреты) остаются открытыми.
- T-104b: добучение v4-7B, порог 7/10 не пересматривался (решение Владельца).

---

## 6. Новые KI

KI-075 (a11y доски), KI-076 (облачный деплой), KI-077 (test isolation).
Итог: **77 записей — 25 Open / 52 Closed**.

---

## 7. Обоснование

- **T-135 — консервативная эвристика:** проверяем только явную атрибуцию с
  номером хода; без ссылки/вне диапазона — skip, чтобы не давать FP.
- **T-136 — board-only бенчмарк:** не требует Stockfish/БД, гоняется в CI;
  разметка зафиксирована (26 кейсов, 3 фазы).
- **T-140 — отдельный job:** не замедляет mocked E2E; stub-LLM детерминирован
  и не требует ключей; auto-verify только вне prod.
- **T-141 — scheduler без docker.sock:** тот же образ/volumes, минимум
  привилегий; алерт/heartbeat best-effort.
- **Релиз v1.6.0:** включены все закрытые задачи 67–70; открытые ограничения
  явно перечислены в KNOWN_ISSUES и CHANGELOG.


