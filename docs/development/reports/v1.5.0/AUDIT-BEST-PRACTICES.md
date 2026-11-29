# Аудит best practices — ChessAnnotator (2026-11-29)

**Тип:** архитектурный аудит (read-only) по инициативе Владельца проекта.
**Статус:** ✅ завершён, решения Владельца получены: KI-062…KI-074 зарегистрированы,
итерация 67 стартует с T-139.
**Метод:** три независимых аудита (backend, frontend, статусы/документы) + firsthand-проверка
Critical/High-фактов. Источник истины — `SPEC.md`; порядок работ — `TODO.md`;
правила — `RULES.md` (特别是 §2.18, §5.1, §9).

---

## 1. Файлы (+/−)

Изменений кодом нет. Проанализированы:

- документы: `RULES.md`, `SPEC.md`, `TODO.md`, `KNOWN_ISSUES.md`, `RELEASES.md`,
  `CHANGELOG.md`, `README.md`, `PROMPT_CURRENT.md`, `ARCHITECTURE.md`, `USER_GUIDE.md`;
- backend: 92 модуля `app/**/*.py`, 15 миграций, 110 тестовых файлов (968 unit /
  340 integration / 15 плоских);
- frontend: всё `web/src/`, 15 spec-файлов `web/e2e/`, `package.json`,
  `playwright.config.ts`, `vite.config.ts`;
- инфраструктура: `.github/workflows/ci.yml`, `docker-compose*.yml`, `Dockerfile`, `deploy/`.

## 2. Покрытие

Сверка статусов — с `git log`/`git status`, SPEC §9 и реальным кодом. Проверки
воспроизводимы командами из §4. Критичные обвинения (GDPR, structlog, XFF,
prod-дефолты, health) перепроверены лично по файлам, а не только агентами.

## 3. Результаты — где остановились

| Факт | Значение |
| :--- | :--- |
| Ветка | `main`, чистая; HEAD `abd1766` (20.11.2026) |
| Итерация | **66** (merge `75c59dd`), частично закрытая: T-018, KI-034 ✅; **T-104b `[~]`** |
| Качество AI | **3.20/10** при цели 7/10 (baseline 4B — 4.40/10); KI-060 Open |
| Тесты | 1487 passed / 17 skipped / 1 xfailed; 132 frontend unit; 34 E2E-сценария × 2 проекта |
| Документы | CHANGELOG застыл на `[1.2.0]` (2026-10-30); PROMPT_CURRENT — на итерации 24 |
| План | Фаза 9 (T-135…T-138) объявлена «главным приоритетом»; зависимости уже `[x]` |

**Сильные стороны (best practice соблюдены):** JWT+Argon2id+refresh-denylist, ролевая
изоляция, rate limit с `Retry-After`, единый `{"detail","code"}`, W3C trace-id + OTel +
Grafana-алерты, пул Stockfish с SLA-тестом, circuit-breaker LLM, arq-очередь с recovery,
15 миграций с roundtrip в CI, PWA/i18n/SSE, ≥74% unit-тестов. Критичных дефектов в UI нет.

## 4. Smoke — как проверяется

```powershell
# GDPR-разрыв: SPEC обещает, кода нет
Select-String -Path docs/development/SPEC.md -Pattern "DELETE.*users/me"  # строка 299
Select-String -Path app/api/v1/users.py -Pattern "users/me"              # только /usage

# Логи: structlog не сконфигурирован
grep -rn "structlog.configure\|JSONRenderer" app   # 0 совпадений

# Прод-дефолты
grep -n "auth_cookie_secure\|OTEL_ENABLED\|postgres_password" app/config.py
grep -n "AUTH_COOKIE_SECURE\|OTEL_ENABLED\|POSTGRES_PASSWORD" docker-compose.prod.yml

# Доверие proxy-заголовкам
grep -n "x-forwarded-for\|x-user-id\|TRUST_FORWARDED_FOR" app/audit.py app/api/ratelimit.py app/finops.py

# Фронтенд
grep -n '"zod"' web/package.json                                   # 0
$files = Get-ChildItem -Recurse web/src -Include *.tsx
(Select-String $files.FullName -Pattern 'tabIndex','onKeyDown').Count   # 1 + 1
```

## 5. Что не так — нереализованные best practices

### 5.1. Функции / backend

| P | Пробел | Факт (файл:строка) | Почему best practice |
| :--- | :--- | :--- | :--- |
| **Critical** | **GDPR: SPEC врёт коду** | `app/api/v1/users.py:74` — только `/usage`; `SPEC.md:299-300,345-349` описывает `DELETE /v1/users/me` и `GET /v1/users/me/export` как работающие; `TODO.md:1470` — `[ ]` | Право на удаление/экспорт — юридическое требование; расхождение SPEC↔код ломает RULES §5.1 |
| High | SSRF-защита | `RULES.md:350-352`; `app/llm/openai_client.py:391`, `app/rag/embedder.py:175` создают `httpx.AsyncClient` напрямую; allowlist из DESIGN отсутствует | Единый SafeHttpClient с DNS-валидацией/rebinding |
| High | Подмена IP/аудита | `app/audit.py:202-223`, `app/api/ratelimit.py:159-168` безусловно доверяют `X-Forwarded-For`/`X-User-Id`; `app/finops.py:598` — только при `TRUST_FORWARDED_FOR=true` | Клиент обходит лимит и подписывает аудит чужим id |
| High | Прод-безопасность | `app/config.py:41` `auth_cookie_secure=False`, не переопределён в `docker-compose.prod.yml`; `POSTGRES_PASSWORD` дефолтится в `chess_dev_password` (`:21,90`) | Refresh-cookie без `Secure`; нужен fail-fast на dev-дефолты |
| High | Health ≠ liveness/readiness | `app/api/v1/health.py:67-83` всегда HTTP 200, даже при `degraded`; `/live`, `/ready` нет | Балансировщик должен снимать трафик с неготового инстанса |
| High | Единый контракт ошибок | 422 FastAPI — массив `loc/msg/type`; `/v1/ingest:49,56` — голый `HTTPException`; нет RFC 9457 | Один машиночитаемый формат + correlation ID |
| High | Идемпотентность мутаций | `/analyze:120-169`, `/commentary:135-194`, `/chat:144-188` создают новые записи при повторе | Повтор платной операции должен быть безопасным |
| High | Сквозной бюджет времени | Нет `deadline_ms`, `statement_timeout`, адаптации глубины; SLA срывается на 160+ полуходах (KI-017) | Верхняя граница времени для запроса и внешних вызовов |
| High | JSON-логи | `structlog.configure` в `app/` отсутствует; `Settings.log_level` (`config.py:16`) не применяется | RULES §3.1 требует structlog JSON |
| High | Coverage gate | `pytest-cov` есть (`pyproject.toml:74`), но `--cov` нет в `addopts` и CI | Порог ≥80% должен блокировать мерж |
| Med | Pydantic strict | Только 2 модели auth (`auth.py:209,245`); остальные принимают `"5"`→`5` | RULES §7.4 |
| Med | Лимиты файлов/MIME | `ingest.py:26,59-88` — 5 МБ без MIME; `/analyze` — 100k символов; нет ZIP-бомб | RULES §7.4 |
| Med | Версия API / docs в проде | Только `/v1`; нет `Sunset`; `/docs` без auth в проде | Жизненный цикл контракта |
| Med | Пагинация | `/games` — только `limit` 1..50, без cursor/total | Cursor-based pagination |
| Med | Correlation ID | `X-Request-Id` принимается, но не эхо-возвращается (`tracing.py:76-84`) | Сквозная корреляция |
| Med | Дифференциация rate limit | Один лимит 10/мин; `/admin/login` (`admin.py:311`) не защищён | Отдельные квоты на auth |
| Med | Circuit-breaker в памяти | `app/llm/router.py:122,230`; при `WORKERS>1` цепь не разделена | Разделяемое состояние Redis |
| Med | Инвалидация кэшей | Pub/Sub только у промптов; 3 кэша живут по TTL | Event-based invalidation |
| Med | Пул БД/учёт | `app/db/session.py:9-15` — только `pool_pre_ping`; `usage_daily` fire-and-forget (KI-049) | Явный бюджет соединений, надёжный учёт |
| Med | Слои | ORM в роутерах; приватные хелперы между роутерами; `LevelName` в 3 файлах | router → service → repository |
| Med | Тесты миграций | CI проверяет только roundtrip всей головы | RULES §4.1: тест каждой миграции |
| Med | OTel в проде | `OTEL_ENABLED=false` по умолчанию, не включён в prod; алерты без каналов | Наблюдаемость «из коробки» |
| Low | Тихие исключения | `except Exception: pass` — `games.py:88-89`, `users.py:90`, `pubsub.py:102,107`, `admin.py:887-888` | KNOWN_ISSUES:14 |
| Low | Retention | prune-скрипты без шедулера; Grafana `admin/admin` | cron/k8s CronJob, смена дефолтов |

### 5.2. Интерфейс / frontend

| P | Пробел | Факт | Почему best practice |
| :--- | :--- | :--- | :--- |
| **High** | Runtime-валидация ответов | `api.ts:174` — `JSON.parse(text) as T`; SSE `as unknown as` (`:619-626`); Zod нет | Защита границы API |
| **High** | Клавиатурная доступность | Ходы/граф/доска — только клик/drag (`MoveList.tsx:47-67`, `EvalGraph.tsx:55-111`, `Board.tsx:54-60`); нет skip-link | WCAG 2.1.1/2.1.2 |
| **High** | Управление фокусом | `UsageBadge.tsx:112-172` без Escape/focus trap; `ProfileMenu.tsx:37-115` без стрелок | WAI-ARIA Dialog/Menu |
| **High** | Таймауты и retry | `api.ts:58-83,544-574` — нет `AbortSignal.timeout`; обрыв SSE не переподписывается | Transient-ошибки |
| **High** | Компонентные тесты | Только `.test.ts`; нет `.test.tsx` и jsdom (`vite.config.ts:79-83`) | Тест loading/error/ARIA |
| Med | Tailwind vs CSS | RULES §3.2 предписывает Tailwind 4; факт — 1567 строк CSS (`styles.css`) | KI-007 |
| Med | Code-split | Lazy 2 страницы (`App.tsx:28-29`); вход ≈263 kB gzip | Lazy редких маршрутов |
| Med | i18n-хардкод | `Layout.tsx:48`, `Skeleton.tsx:24`, `api.ts:81,572`, `format.ts:19-43` | RULES §3.2 |
| Med | aria-live/язык/фокус | Стрим без `aria-live`; `<html lang="ru">` не меняется; `:focus-visible` на 6 селекторах; нет `prefers-reduced-motion` | WCAG |
| Med | Оптимистичный UI | Сообщение чата не откатывается при ошибке (`ChatPanel.tsx:67,95-100`) | Rollback/failed |
| Med | Защита от двойных отправок | Только `disabled` на кнопке | Guard в обработчике |
| Med | MIME файла | `pgnFile.ts:25-39`; `accept` содержит `text/plain`, валидатор отклоняет | RULES §7.4 |
| Med | A11y/coverage/screenshot-тесты | Нет axe/pa11y, `test:coverage`, `toHaveScreenshot`; DoD T-020 не выполнен | RULES §4.4 |
| Med | Виртуализация/memo | Все элементы списков в DOM; нет `React.memo`; typewriter каждые 12 мс | Windowing/батчинг |
| Med | Шахматный UX | Нет drag&drop PGN, переворота доски, экспорта варианта, NAG/вариантов, выбора превращения | Ожидаемый уровень |
| Low | Прочее | Нет toast/undo/пагинации/светлой темы/копирования FEN; PWA autoUpdate; расхождение USER_GUIDE:153 с chatStore | — |

### 5.3. Критерии приёмки SPEC §9 — не закрыты

| Критерий | Цель | Факт |
| :--- | :--- | :--- |
| Стиль LLM-as-judge | ≥7/10 | **3.20/10** (KI-060) |
| Слепой тест 10 шахматистов | 80%+ | не проведён при T-024 `[x]` (README:245,458) |
| Recall ключевых моментов | ≥95% | не измерен при T-023 `[x]`; T-136 в плане |
| Латентность | ≤30 с / 40 ходов | держится до ~160 полуходов (KI-017) |
| Стоимость | ≤$0.005 / ≤$0.10 | отчёта «стоимость на комментарий/уровень» нет |

**Процессный разрыв:** CHANGELOG не содержит `[1.3.0]`…`[1.5.0]`; README, PROMPT_CURRENT,
ARCHITECTURE, USER_GUIDE указывают устаревшие версии. Термины «best practice»/«industry»
в документах проекта отсутствуют — практики не ведутся как отдельный трек.

## 6. Новые KI (зарегистрированы по RULES §9)

KI-062 (Critical, GDPR SPEC↔код), KI-063 (High, SafeHttpClient), KI-064 (High, XFF),
KI-065 (High, prod cookie/секреты), KI-066 (High, live/ready), KI-067 (High, ошибки),
KI-068 (High, идемпотентность), KI-069 (High, JSON-логи), KI-070 (High, coverage gate),
KI-071 (High, Zod), KI-072 (High, a11y клавиатура/фокус), KI-073 (High, timeouts/retry/компонентные тесты),
KI-074 (Med, дрейф документации). KI-057 (signed URL) закрывается T-139.

## 7. Обоснование и план

Приоритизация по риску: GDPR — единственный Critical (юридическое требование и ложь в SPEC).
Далее — доверие к границе (IP/cookie/ошибки/идемпотентность), затем измеримость
(JSON-логи/coverage/readiness), затем UI (Zod и клавиатура — максимальный ROI), затем
косметика (виртуализация/toast/тема).

**План итераций** (зависимости задач уже `[x]`, RULES §1 не нарушается):

1. **67 — Compliance & Trust:** T-139 + KI-063/064/065 + KI-074.
2. **68 — API Reliability:** KI-066/067/068 + T-137 + KI-069/070.
3. **69 — Frontend Resilience & A11y:** KI-071/072/073 + route boundaries + тесты.
4. **Далее:** T-135/T-136, T-140, T-141, T-123.

**Блокер по RULES §1/§9:** T-104b не может считаться готовой до решения Владельца по качеству
(3.20/10 при цели 7/10, LM Link offline). Не «доделать ещё немного», а отдельное решение:
либо данные/обучение, либо пересмотр порога в SPEC.
