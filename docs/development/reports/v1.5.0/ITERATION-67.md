# Итерация 67 — GDPR Compliance & Signed Exports (T-139, KI-062/KI-057)

**Дата:** 2026-11-29
**Статус:** ✅ завершена — SPEC↔код согласованы, подписанные ссылки работают,
отчёт по RULES §2.18 (7 разделов).
**Ветка:** `iter/67-gdpr-compliance` (от `main` @ `abd1766`).
**Коммиты:** `dffe014` (аудит + KI), `42fc3c2` (код/тесты), docs-коммит.

**Исходное состояние.** `SPEC.md:299-300,345-349` описывал `DELETE /v1/users/me`
и `GET /v1/users/me/export` как реализованные, но в `app/api/v1/users.py` был
только `GET /users/me/usage`; KI-062 (Critical) и KI-057 (signed URL) открыты.
Решение Владельца от 2026-11-29: зарегистрировать KI-062…KI-074, сохранить аудит
best practices, стартовать итерацию 67 с T-139.

---

## 1. Файлы (+/-)

### Новые файлы

| Файл | Назначение |
| :--- | :--- |
| `docs/development/reports/v1.5.0/AUDIT-BEST-PRACTICES.md` | Аудит best practices (функции и интерфейс), 7 разделов |
| `docs/development/reports/v1.5.0/ITERATION-67.md` | Этот отчёт |
| `docs/development/reports/iteration-67/STEP-01_AUDIT_KI.md` | Шаг 1: аудит и реестр KI |
| `docs/development/reports/iteration-67/STEP-02_T139_IMPLEMENTATION.md` | Шаг 2: реализация T-139 |
| `app/signed_exports.py` | Подпись/проверка ссылок: TTL, отдельный scope `export:download`, ресурсы `gdpr`/`dataset` |
| `app/gdpr.py` | Удаление аккаунта и сборка ZIP-архива данных пользователя |
| `tests/unit/test_signed_exports.py` | 5 unit-тестов подписи (TTL, scope, подмена, тип) |
| `tests/integration/test_gdpr.py` | 5 integration-тестов GDPR-эндпоинтов |

### Изменённые файлы

| Файл | Изменение |
| :--- | :--- |
| `app/api/v1/users.py` | `DELETE /users/me`, `GET /users/me/export`, публичный `GET /users/me/export/download` |
| `app/api/v1/admin_exports.py` | Подписанный `download_url`; `_optional_export_actor` — ссылка или JWT/cookie (KI-057) |
| `app/config.py` | `export_link_ttl_min=15`, `export_link_secret` |
| `app/errors.py`, `app/i18n.py` | `ExportLinkInvalidError` (401, `export_link_invalid`) + RU/EN |
| `app/main.py` | Rate limiting для GDPR-эндпоинтов и публичного download |
| `.env.example` | `EXPORT_LINK_TTL_MIN`, `EXPORT_LINK_SECRET` |
| `tests/integration/test_export_jobs.py` | Ожидание подписанного `download_url` (KI-057) |
| `TODO.md`, `docs/KNOWN_ISSUES.md`, `docs/CHANGELOG.md`, `docs/development/SPEC.md`, `README.md`, `docs/development/RELEASES.md` | Статусы, счётчики, контракт, журнал |

**Не трогались:** схема БД (миграций нет), фронтенд (`web/`), стек зависимостей
(`itsdangerous` уже в `pyproject.toml`).

---

## 2. Покрытие

| Слой | Тест | Что проверено |
| :--- | :--- | :--- |
| Unit | `test_signed_exports.py` (5) | валидный roundtrip; истечение TTL; чужой scope; чужой kind; подмена токена; path traversal в ресурсе |
| Integration | `test_gdpr.py::test_delete_me_requires_jwt` | DELETE без токена → 401 `unauthorized` |
| Integration | `test_delete_me_removes_all_data_and_writes_audit` | удаление User/Game/LlmCall/UsageDaily; данные второго пользователя нетронуты; аудит `user.delete`; старый токен → 401 |
| Integration | `test_export_me_signed_url_and_archive_isolation` | подписанный URL; скачивание без JWT; ZIP содержит PGN только владельца; manifest с user_id |
| Integration | `test_export_link_expired_or_foreign_scope_rejected` | просрочка и чужой scope → 401 `export_link_invalid` |
| Integration | `test_dataset_download_accepts_signed_url` | подписанный `download_url` админ-джобы качается без Bearer (KI-057) |
| Регресс | `tests/integration/test_export_jobs.py` | обновлённое ожидание подписанного `download_url` |

Новых тестов: **10** (5 unit + 5 integration). Интеграционные — на реальном
PostgreSQL (поднят `docker compose`), изоляция: каждый тест создаёт своих
пользователей и чистит данные в `finally` (RULES §4.4).

---

## 3. Результаты

**Build:** 0 ошибок / 0 предупреждений (Python, сборка не требуется).
**Tests:** 1497 passed, 17 skipped, 1 xfailed, 6 warnings (138.16 с, exit 0).

| Проверка | Команда | Результат |
| :--- | :--- | :--- |
| Новые unit | `pytest -q tests/unit/test_signed_exports.py` | `5 passed` (exit 0) |
| Новые integration | `pytest -q tests/integration/test_gdpr.py` | `5 passed` (exit 0) |
| Полная сюita | `pytest -q` | `1497 passed, 17 skipped, 1 xfailed, 6 warnings in 138.16 s` (exit 0) |
| Линтер | `ruff check .` | `All checks passed!` |
| Типы | `mypy app` | `Success: no issues found in 94 source files` |
| Схема | `alembic check` | изменений нет — новая миграция не нужна |

**Миграции.** Схема не менялась: архив пишется в `EXPORT_DIR`, подпись — в
строке запроса; новых колонок/таблиц нет.

---

## 4. Smoke

Сценарий 1 (удаление, integration):

```text
User A (игра + ход + мотив + комментарий + правка + llm_call + usage_daily)
User B (своя игра)
DELETE /v1/users/me (Bearer A) → 200 deleted=true
БД: user/game/llm_call/usage_daily для A → 0; игра B → 1
audit_logs: action=user.delete, target_id=str(A.id) → 1
GET /auth/me (Bearer A) → 401
```

Сценарий 2 (экспорт):

```text
GET /v1/users/me/export (Bearer A) → 200
download_url = /v1/users/me/export/download?token=...
GET download_url (без Authorization) → 200 application/zip
ZIP: profile.json, games.jsonl, ..., manifest.json; PGN A есть, PGN B нет
Тот же token с истёкшим iat / scope=admin-session → 401 export_link_invalid
```

Сценарий 3 (KI-057):

```text
GET /v1/admin/exports/jobs/{id} (admin JWT) → download_url?token=...
GET download_url (без JWT) → 200 NDJSON; прежний путь с JWT → работает
```

---

## 5. Что не так

- **KI-063…KI-074 остаются открытыми** — это отдельные задачи итераций 68/69.
  Аудит зафиксировал 1 Critical (KI-062 → закрыт) и 12 High/Med.
- **T-104b не закрыт:** 3.20/10 при цели 7/10, LM Link offline. Требуется
  решение Владельца (RULES §1/§9), а не «ещё одна итерация blind».
- **Синхронная сборка ZIP:** для очень больших аккаунтов выгрузка может быть
  медленной. Filename строится только из числового id и uuid, путь проверяется
  через `is_relative_to(EXPORT_DIR)`; вынос в arq — отдельная задача при росте.
- **Аудит download** пишется best-effort в той же сессии; при падении БД
  скачивание всё равно состоится (лог останется в structlog).
- **Старые документы** (PROMPT_CURRENT, ARCHITECTURE, USER_GUIDE) по-прежнему
  показывают устаревшие версии — зафиксировано в KI-074, не часть итерации.
- **Frontend не трогался** — typecheck/build зелёные по состоянию итерации 66.

---

## 6. Новые KI

**Новых KI в этой итерации нет.** KI-062…KI-074 зарегистрированы на шаге 1;
KI-057 и KI-062 закрыты на шаге 2. KI-063…KI-074 остаются Open.

---

## 7. Обоснование

- **Почему явные DELETE, а не `session.delete(user)`.** FK `games.user_id`,
  `commentaries.user_id`, `llm_calls.*` объявлены `ON DELETE SET NULL`;
  наивное удаление пользователя оставило бы партии и телеметрию без владельца
  — прямое нарушение GDPR «удалить все данные». Явные `DELETE` в одной
  транзакции дают детерминированный результат и счётчики для аудита.
- **Почему отдельная подпись вместо access-JWT.** Подписанная ссылка — публичный
  канал: если переиспользовать `decode_token`, скомпрометированная ссылка дала
  бы полный доступ к API. `app/signed_exports.py` использует отдельную соль,
  явный `scope="export:download"`, TTL и проверку ресурса; подмена job_id или
  имени файла отклоняется.
- **Почему без миграции/воркера.** Т-139 требует только два эндпоинта и
  подписанную ссылку; переиспользование `export_jobs` потребовало бы новых
  колонок и arq-задачи без выигрыша в надёжности на текущих объёмах. Схема
  осталась без дрейфа (`alembic check`), что упрощает откат.
- **Почему `get_current_user`, а не `get_current_verified_user`.** GDPR-право
  на удаление/экспорт не должно блокироваться неподтверждённым email.
  Владелец всегда берётся из JWT, никогда из пути или тела запроса.
