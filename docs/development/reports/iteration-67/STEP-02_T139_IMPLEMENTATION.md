# STEP-02 — Реализация T-139: GDPR и подписанные ссылки (2026-11-29)

**Итерация:** 67 · **Задача:** T-139 · **Статус:** ✅

## 1. Что сделано

1. `app/gdpr.py`: явное удаление всех данных пользователя в одной транзакции, аудит `user.delete` до удаления; сборка ZIP-архива в `EXPORT_DIR`.
2. `app/signed_exports.py`: `itsdangerous`-подпись, TTL 15 мин, scope `export:download`, проверка ресурса и типа.
3. `app/api/v1/users.py`: `DELETE /users/me`, `GET /users/me/export`, публичный `GET /users/me/export/download`.
4. `app/api/v1/admin_exports.py`: подписанный `download_url` + `_optional_export_actor` (ссылка или JWT/cookie) — KI-057.
5. `app/config.py`, `app/errors.py`, `app/i18n.py`, `app/main.py`, `.env.example`: настройки, ошибка 401 + локализация, rate limiting.
6. Тесты: 5 unit (`test_signed_exports.py`) + 5 integration (`test_gdpr.py`), обновлён `test_export_jobs.py`.

## 2. Проверки

| Проверка | Команда | Результат |
| :--- | :--- | :--- |
| Unit | `pytest -q tests/unit/test_signed_exports.py` | `5 passed` (exit 0) |
| Integration | `pytest -q tests/integration/test_gdpr.py` | `5 passed` (exit 0) |
| Полная сюита | `pytest -q` | `1497 passed, 17 skipped, 1 xfailed, 6 warnings in 138.16 s` |
| Линтер | `ruff check .` | `All checks passed!` |
| Типы | `mypy app` | `Success: no issues found in 94 source files` |
| Миграции | `alembic check` | изменений нет |

## 3. Файлы

| Файл | Изменение |
| :--- | :--- |
| `app/gdpr.py` | новый: `delete_user_data`, `build_user_export`, `DeletionCounts` |
| `app/signed_exports.py` | новый: `sign_export_link`, `verify_export_link`, `ExportClaims` |
| `app/api/v1/users.py` | 3 новых эндпоинта + 2 Pydantic-схемы |
| `app/api/v1/admin_exports.py` | подпись `download_url`, `_optional_export_actor` |
| `app/config.py`, `app/errors.py`, `app/i18n.py`, `app/main.py`, `.env.example` | TTL/секрет, `export_link_invalid`, лимиты |
| `tests/unit/test_signed_exports.py`, `tests/integration/test_gdpr.py` | новые тесты |
| `tests/integration/test_export_jobs.py` | ожидание подписанной ссылки |

## 4. Проблемы и отклонения

- KI-062 и KI-057 закрыты; KI-063…KI-074 остаются открытыми.
- Схема БД не менялась: `alembic check` без дрейфа — миграция не создавалась.
- Окружение: локальный Postgres/Redis поднят; LM Studio/cairosvg-зависимые тесты пропущены (как и в итерации 66).
- Отклонений от RULES не было: новый код — `ruff`/`mypy`/тесты, без `print()` и «голых» исключений.

## 5. Обоснование решений

Явные `DELETE` вместо каскада: FK `SET NULL` оставил бы бесхозные записи —
нарушение GDPR. Отдельная подпись вместо JWT: публичная ссылка не должна давать
права API. Без арq/миграции: текущие объёмы малы, схема остаётся стабильной.
`get_current_user` вместо verified: GDPR-доступ не должен зависеть от email-верификации.

## 6. Что дальше

Шаг 3: documentation sync (TODO, KNOWN_ISSUES, SPEC, CHANGELOG, README, RELEASES),
итоговый отчёт §2.18, коммит и публикация.
