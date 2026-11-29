# STEP-03 — Синхронизация документации и финал итерации 67 (2026-11-29)

**Итерация:** 67 · **Задача:** T-139 (отчёт) · **Статус:** ✅

## 1. Что сделано

1. `TODO.md`: T-139 → `[x]`, добавлен статус итерации 67.
2. `docs/KNOWN_ISSUES.md`: KI-057 и KI-062 → Closed, счётчики 74 (Open 35, Closed 39), объяснения закрытия.
3. `docs/development/SPEC.md` §5: добавлен `GET /users/me/export/download`, GDPR-параграф обновлён под реализацию.
4. `docs/CHANGELOG.md`: записи в `[Unreleased]` (Added: GDPR + signed links).
5. `README.md`: статус (итерация 67), тесты 1497, реестр 74/35/39, API-строка с GDPR.
6. `docs/development/RELEASES.md`: раздел итерации 67; создан `reports/v1.5.0/ITERATION-67.md`.

## 2. Проверки

| Проверка | Команда | Результат |
| :--- | :--- | :--- |
| Финальные тесты | `pytest -q` | `1497 passed, 17 skipped, 1 xfailed, 6 warnings` |
| Линтер | `ruff check .` | `All checks passed!` |
| Типы | `mypy app` | `Success: no issues found in 94 source files` |
| Документы | grep по `[x] T-139`, `KI-057 Closed`, `KI-062 Closed` | найдены |

## 3. Файлы

| Файл | Изменение |
| :--- | :--- |
| `TODO.md`, `docs/KNOWN_ISSUES.md`, `docs/CHANGELOG.md` | статусы и счётчики |
| `docs/development/SPEC.md`, `README.md` | контракт и кнопки статуса |
| `docs/development/RELEASES.md`, `reports/v1.5.0/ITERATION-67.md` | отчёт по RULES §2.18 |

## 4. Проблемы и отклонения

- KI-074 (дрейф PROMPT_CURRENT/ARCHITECTURE/USER_GUIDE) остаётся open — отдельная задача.
- Строка истории в сводке KNOWN_ISSUES была повреждена ещё до итерации 67 (вставка про KI-034); не переписывалась, чтобы не терять историю.

## 5. Обоснование решений

Документация обновляется в том же коммите, что и код (RULES §5.2: PR без
обновления документации не мержится). Итоговый отчёт использует 7 разделов
RULES §2.18; пошаговые — формат RULES §12.

## 6. Что дальше

Итерация 68 — API Reliability: KI-066/067/068 + T-137 + KI-069/070.
