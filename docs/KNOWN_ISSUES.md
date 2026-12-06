# Known Issues — ChessAnnotator

Реестр известных проблем, ограничений и отклонений окружения.
Формат записи (`RULES.md` §9.2):

```
## KI-NNN · Open|Closed · Low|Med|High|Critical · <модули>
**Симптом.** …
**Причина.** …
**Обход / текущее поведение.** …
**План закрытия.** …
```

Правило: любое отклонение — здесь. «Замазать» молча (широкий `except`,
`--passWithNoTests`, отключённый линтер) запрещено: запись в реестр
обязательна.

## Сводка

| KI | Статус | Severity | Модули | Суть |
| :--- | :--- | :--- | :--- | :--- |
| KI-001 | **Closed** | Low | infra, dev-env | Хостовый порт Redis `6380` занят чужим контейнером. **Закрыт в итерации 78:** `REDIS_PORT`/`REDIS_URL` настраиваются, `.env.example` и GETTING_STARTED документируют `6381`; `docker compose config` подтверждает проброс |
| KI-002 | **Closed** | Low | api, dev-env | Хостовый порт `8000` занят чужим контейнером. **Закрыт в итерации 78:** API запускается с `--port`, Vite читает `VITE_API_PROXY`; локальный стенд использует `8010` |
| KI-003 | **Closed** | Low | db, migrations | `downgrade` не удаляет расширение `vector`. **Закрыт в итерации 78 (won't fix):** расширение — свойство БД, `DROP ... CASCADE` удалил бы чужие объекты; для чистой БД — `docker compose down -v` |
| KI-004 | Open | Low | api, typing | `redis.asyncio.from_url` без аннотаций → узкий `type: ignore` |
| KI-005 | Open | Low | tests | `StarletteDeprecationWarning` про `httpx`/`TestClient` |
| KI-006 | **Closed** | Low | engine, env | Бинарник Stockfish вне репозитория. **Закрыт в итерации 78:** `scripts/install_stockfish.py` (Windows/Linux/macOS, архив/сеть, UCI-проверка, `.env`), 17 unit-тестов, README и GETTING_STARTED |
| KI-007 | **Closed** | Low | docs | README заявлял Vite 8 / Vitest 4. **Закрыт в итерации 75:** таблица стека соответствует `web/package.json` (React 19, Vite 6, Vitest 2, react-chessboard 5.12.1); Tailwind/xyflow в проекте не заявлены |
| KI-008 | **Closed** | Med | ci, web | CI-шаг `pnpm test` — no-op. **Закрыт в T-019/T-026:** 14 Vitest-тестов, `--passWithNoTests` убран |
| KI-009 | **Closed** | Low | docs | README ссылался на не созданные документы. **Закрыт в T-026:** USER_GUIDE, ASSISTANT_LEVELS, MANUAL_TESTING_GUIDE, ARCHITECTURE созданы |
| KI-010 | **Closed** | Low | tests | Тесты лежали и плоско (`tests/*.py`), и по RULES §4.3. **Закрыт в итерации 75:** `test_health.py` → `tests/integration/`, `test_models.py` разделён на `tests/unit/test_schema_metadata.py` и `tests/integration/test_schema_db.py` |
| KI-011 | Open | Med | ingestion | Нет полной базы ECO/opening book: ECO только из заголовка + курируемая таблица; детект транспозиций относительной теории невозможен |
| KI-012 | **Closed** | Med | ingestion | `python-chess` молча обрывал разбор PGN на неизвестном токене (``2. Zz9``). **Закрыт в итерации 75:** проверка покрытия movetext токенами `MOVETEXT_REGEX` + номерами ходов; неизвестный токен → `InvalidPgnError`, xfail-тест стал обычным |
| KI-013 | **Closed** | Low | engine, infra | TCP-режим движка (`STOCKFISH_HOST`) не работал. **Закрыт в итерации 76:** `app/engine/transport.py` (`LocalUciTransport` / `TcpUciTransport`), выбор по `STOCKFISH_HOST`, TCP-тесты на локальном UCI-сервере; библиотека `stockfish` (py) остаётся неиспользуемой |
| KI-014 | **Closed** | Med | engine, api | N+1 поисков подряд → 41 с > 30 с. **Закрыт в T-009:** пул из 4 процессов, SLA 14.6 с |
| KI-015 | **Closed** | Low | api, infra | Rate limiting fail-open при недоступном Redis + гонка `INCR`/`EXPIRE`. **Закрыт в итерации 77:** атомарный Lua `INCR`+TTL с лечением ключа без TTL; fail-open остаётся дефолтом, `RATE_LIMIT_FAIL_CLOSED=true` даёт 503 |
| KI-016 | **Closed** | Low | api | `analysis_id` = `games.id` (bigint строкой). **Закрыт в итерации 79:** `games.public_id UUID` (миграция), API отдаёт UUID в `analysis_id` и `GameListItem.id`; legacy числовой id принимается во всех ручках |
| KI-017 | **Closed** | Low | api, engine | SLA держался до ~160 полуходов. **Закрыт в итерации 68 (T-137):** `deadline_ms` + адаптивный бюджет в `app/engine/budget.py`; бенчмарк 200 полуходов — 7.3 с при бюджете 30 с |
| KI-018 | **Closed** | Low | db | `moves.multipv` не заполнялся. **Закрыт в T-010:** сохраняются PV-линии позиции до хода |
| KI-019 | **Closed** | Med | motifs | **Закрыт в итерации 70 (T-136):** fixture 26 кейсов, `hanging_piece` и `fork` — precision/recall 100% (FP=0), CI-порог 80%; см. `reports/MOTIF_BENCHMARK.md` |
| KI-020 | **Closed** | Low | policy | Жертвы отбрасывались как «зевки». **Закрыт в T-012:** ход с `mate > 0` разрешён всегда |
| KI-021 | **Closed** | Low | llm | `cost_usd` не считался. **Закрыт в T-031:** цена из конфига, `LLMUsage.cost_usd`, запись в `commentaries` и OTel-спан |
| KI-022 | **Closed** | Low | llm, infra | Холодный старт LM Studio ≈ 12 с. **Закрыт в T-014:** прогрев в lifespan (≈1 с тёплый) |
| KI-023 | **Closed** | Med | llm, validator | **Закрыт в итерации 70 (T-135):** атрибуция `fork`/`pin`/`hanging_piece` и «лучшего хода» (включая PV) сверяется с `MoveAnalysis`; FP ≤5% на 5 замороженных партиях; геометрия связки остаётся эвристикой (документировано) |
| KI-024 | **Closed** | Low | llm | Локальная модель ~9 ток/с. **Закрыт в T-032:** SSE-стриминг, текст виден сразу |
| KI-025 | **Closed** | Med | rag | Хеш-эмбеддинги 1024. **Закрыт:** LMStudioEmbedder 768 + миграция `vector(768)` |
| KI-026 | **Closed** | High | api, security | `/v1/ingest` без auth. **Закрыт:** `X-Admin-Token` + constant-time compare |
| KI-027 | **Closed** | Med | docs, process, web | Checkout отставал от постановки. **Закрыт в T-031/T-032:** UI, chess.js, i18n, Zustand, GET games, SSE |
| KI-028 | **Closed** | Med | api, llm | Чат без SSE. **Закрыт в T-032:** `/v1/chat/stream`, typewriter-клиент |
| KI-029 | **Closed** | High | db, dev-env | `password authentication failed for user "chess"` из-за старого Docker-тома; закрыт сбросом `down -v` |
| KI-030 | **Closed** | Med | llm, prompts | LLM-as-judge ниже 7/10. **Финально закрыт в итерации 65:** 7B+шумные (3.60) > 3B+чистые (2.60); для 7/10 нужны 7B+чистые данные (GPU 12+ ГБ VRAM). История: LoRA 3B/7B — 2.87/3.33, промпты очищены, пайплайн AMD/GGUF проверен |
| KI-031 | **Closed** | Med | api, finops, security | Тир брался из `X-User-Tier`. **Закрыт в T-033/итерация 18:** тир только по IP из `PRO_IPS`, заголовок игнорируется; `X-Forwarded-For` — только при `TRUST_FORWARDED_FOR=true` |
| KI-032 | **Closed** | Med | prompts, admin, infra | Кэш промптов не инвалидировался между воркерами. **Закрыт в T-029/итерация 18:** Redis Pub/Sub `prompts_updates` + watcher в lifespan |
| KI-033 | **Closed** | Med | audit, admin | Аудит правки промпта писался после commit best-effort. **Закрыт в итерации 19:** аудит в `after_edit`, та же транзакция, сбой откатывает правку |
| KI-034 | **Closed** | Med | cache, llm | Semantic-хит по близкому FEN может переиспользовать комментарий другой партии. **Закрыт в итерации 66 (T-032b):** `analysis_hash` в `prompt_hash`, exact-only для целой партии, `use_cache` |
| KI-035 | **Closed** | High | web, api | `GET /v1/games` без auth/скоупа. **Закрыт в итерации 24 (T-041):** JWT + `games.user_id`, фильтр по владельцу (admin — все), чужой id → 404 |
| KI-036 | **Closed** | Low | deps, auth | passlib несовместим с bcrypt>=4.1. **Закрыт в итерации 26:** passlib убран, Argon2id (argon2-cffi), bcrypt — только legacy-verify |
| KI-037 | **Closed** | Med | auth, security | JWT без отзыва refresh; токены в `localStorage`. **Закрыт в итерации 26:** HttpOnly refresh-cookie, Redis-denylist, `/auth/logout`, ротация с отзывом прежнего jti, access только в памяти |
| KI-038 | **Closed** | Med | finops, auth | Дневной бюджет токенов по IP. **Закрыт в итерации 26:** субъект `user:{id}`/tier из JWT, анонимы — по IP |
| KI-039 | **Closed** | Med | llm, dataset | SFT-пара LoRA учила «переписать комментарий». **Закрыт в итерации 26:** `schema_version=2` — `fact_sheet → commentary`, v1 сохранён как legacy |
| KI-040 | **Closed** | Low | tests, web, ci | **Закрыт в итерации 70 (T-140):** job `e2e-real` в CI поднимает Postgres/Redis/Stockfish + `tests/fixtures/stub_llm.py`; локально auth/analyze/commentary/chat — 4 passed, history — 1 passed/1 skipped |
| KI-041 | **Closed** | Low | auth, security | Остаток KI-037: нет 2FA, верификации email, сброса пароля, отзыва всех сессий. **Закрыт в итерации 32:** `users.is_verified`, `/auth/verify-email`, forgot/reset-password, `logout-all` (`revoked_before`), 403 `email_not_verified`; остаток 2FA/SSO/лимит попыток — KI-056 |
| KI-042 | Open | Low | deps, auth | bcrypt остаётся зависимостью для legacy-verify; rehash в Argon2id только при успешном логине |
| KI-043 | **Closed** | Low | auth, security | User-enumeration по таймингу `/auth/login`. **Закрыт в итерации 27:** dummy-Argon2id для несуществующего email, медианы 55.4/54.8 мс |
| KI-044 | **Closed** | Low | dataset, export | v2-экспорт: `load_analyses` на каждую правку (N+1 при нескольких правках одной партии). **Закрыт в итерации 63:** `AnalysesCache` по `game_id` на время выгрузки — 3 правки = 1 `load_analyses` |
| KI-045 | **Closed** | Low | admin, security | RBAC внутри `/admin`. **Закрыт в итерации 27:** auditor строго read-only (guard + role-aware hooks), admin — PromptAdmin edit |
| KI-046 | **Closed** | Low | observability, llm | Неполный охват `llm_calls`: warmup, `commentary_id`, `cache_hit`. **Закрыт в итерации 28:** warmup-контекст, UPDATE `commentary_id` после commit (sync+SSE), `cache_hit=true` для semantic cache |
| KI-047 | **Closed** | Low | observability | Необработанные 500 без `X-Trace-Id`. **Закрыт в итерации 28:** app-level handler `Exception` → 500 + `X-Trace-Id` из `request.state` |
| KI-048 | **Closed** | Low | db, observability | `llm_calls` без retention/партиционирования. **Закрыт в итерации 29 (retention):** `scripts/prune_llm_calls.py` — батчевый DELETE старше `LLM_CALLS_RETENTION_DAYS` (90); партиционирование — KI-052 |
| KI-049 | Open (частично) | Low | finops, db | **Итерация 70:** месячная агрегация автоматизирована (`app/scheduler.py`), upsert идемпотентен по ключу; остаётся lossless at-least-once (outbox/reconcile) при падении между Redis и INSERT |
| KI-050 | **Closed** | Low | admin, api | Экспорт `edits.jsonl` v2 собирает пакет фактов на каждую строку (медленно на больших объёмах); cookie-сессия админки разбирается вручную. **Закрыт в итерации 31:** таблица `export_jobs`, фоновые джобы `POST /jobs` + статус + download (checksum/размер), форма в админке; аудит `dataset.export` (итерация 29) и `job_id`. Остаток — KI-053 |
| KI-051 | **Closed** | Med | packaging, ci | Production wheel/образ не содержал `scripts/`, а `app` импортировал `scripts.export_dataset` → `uvicorn app.main:app` падал. **Закрыт в итерации 28:** builder'ы вынесены в `app.dataset.export`, скрипт реэкспортирует их; в CI добавлен smoke `docker run --rm image python -c "import app.main"` |
| KI-052 | Open | Low | db, observability | `llm_calls` не партиционирована по месяцам: единственный механизм удержания — батчевый `DELETE` (`prune_llm_calls.py`). Партиционирование потребует нового уникального ключа `(trace_id, span_id, created_at)` и пересоздания таблицы |
| KI-053 | **Closed** | Low | admin, api | Фоновая джоба `export_jobs` жила в API (`BackgroundTasks`), не переживала рестарт. **Закрыт в итерации 32:** arq-воркер (`app/worker.py`, root `worker.py`), enqueue в Redis, recovery `running>15 мин → failed`, docker-сервисы `worker`; retention закрыт в итерации 33 (KI-054), signed URL — KI-057 |
| KI-054 | **Closed** | Low | admin, api | Нет retention `EXPORT_DIR`/`export_jobs` и подписанных ссылок на скачивание. **Закрыт в итерации 33 (retention):** `scripts/prune_export_jobs.py` — батчевое удаление старых строк + файлов внутри `EXPORT_DIR`, `EXPORT_RETENTION_DAYS=7`, cron; signed URL вынесен в KI-057 |
| KI-055 | **Closed** | Low | auth, security | Остаток KI-041: нет frontend-страниц verify/reset и auth-UX. **Закрыт в итерации 33:** `/verify-email`, `/forgot-password`, `/reset-password`, экран «Подтвердите email» в `AuthGate`, меню профиля с «Выйти со всех устройств», i18n RU/EN; остаток (SMTP/2FA/SSO/лимит по email/resend) — KI-056 |
| KI-056 | Open | Low | auth, security | Auth hardening: реальный SMTP/SES, 2FA/TOTP, SSO, per-(email, IP) лимит попыток, resend-verification; frontend и logout-all закрыты в итерации 33 (KI-055) |
| KI-057 | **Closed** | Low | admin, api, security | Скачивание готовых экспортов только по JWT/cookie админки: нет подписанных URL с коротким TTL и отдельным scope. **Закрыт в итерации 67 (T-139):** `app/signed_exports.py` (TTL 15 мин, scope `export:download`), `download_url` админ-джоб подписан, JWT/cookie-путь сохранён; пользовательский GDPR-экспорт качается по ссылке без Bearer |
| KI-058 | **Closed** | Low | llm, web, docs | Английская локализация (T-106 + итерация 35): комментарии, чат, PDF-подписи и ошибки API на en; en-промпты файлами, факт-пакет русский, вычитки носителем не было. **Закрыт в итерации 35:** локализация расширена на PDF/чат/ошибки API; остатки зафиксированы в записи |
| KI-059 | Open | Low | billing, stripe | Живой Stripe-флоу не проверен: нет ключей/аккаунта в этой среде. Контракт покрыт unit-тестами (мок SDK) и integration (реальная проверка HMAC-подписи, webhook меняет `users.tier`); checkout/portal возвращают URL только с реальными ключами |
| KI-060 | Open (частично исправлен) | Med | llm, training, dataset | Языковой дрейф LoRA 7B (`qwen-7b-tokenizer`): в комментарии появляется китайский текст; средняя 3.33/10, переобучение на узком шумном golden-датасете. **Итерация 49:** CJK-детектор в `semantic.py` + retry/вырезание в сервисе, `build_gold_dataset_v2.py` (DeepSeek). **Итерация 52:** на v3-PGN (50 PGN-партий DeepSeek) — **0.00% CJK (0/3)**, средняя **3.67/10**. **Итерация 53:** буферизующий CJK-фильтр в SSE комментария (`CjkStreamBuffer`) — иероглифы не попадают в `delta`, legacy cache-hit очищается. **Итерация 57:** тот же фильтр вынесен в общий `app/streaming.py` и подключён в chat-SSE (`app/chat/streaming.py`); стриминговый остаток KI-060 закрыт. **Итерация 66:** v4-7B на RTX 3060 12 GB — **3.20/10** (baseline v3 3.60, Δ −0.40), **CJK 0/5 после пост-фильтра** (один ответ дал `commentary_cjk_stripped`). Остаётся Open: диапазон только U+4E00–9FFF, порог 7/10 и ориентир 4.40/10 не взяты |
| KI-061 | **Closed** | Med | llm, dataset, training | Format mismatch: v2-FEN учился на упрощённом FEN-пакете, а инференс использует полный PGN-пакет → выдуманные ходы и путаница. **Закрыт в итерации 52:** v3-PGN обучен на 50 PGN-партиях DeepSeek в том же формате, что инференс; 3.67/10 (+1.00 к v2-FEN), галлюцинации снизились |
| KI-062 | **Closed** | **Critical** | api, docs, compliance | GDPR-эндпоинты (`DELETE /v1/users/me`, `GET /v1/users/me/export`) описаны в `SPEC.md:299-300,345-349` как реализованные, но в `app/api/v1/users.py:74` был только `/usage`. **Закрыт в итерации 67 (T-139):** оба эндпоинта + download по подписанной ссылке, 10 тестов, аудит удаления; SPEC↔код снова согласованы |
| KI-063 | **Closed** | High | llm, security | Нет единого `SafeHttpClient`: исходящие запросы шли напрямую, без DNS-проверок. **Закрыт в итерации 71:** `app/security/safe_http.py` — проверка всех A/AAAA, блокировка приватных адресов, DNS pinning, allowlist `OUTBOUND_ALLOWED_HOSTS`; LLM/embeddings через `create_safe_async_client` |
| KI-064 | **Closed** | High | api, audit, finops | `X-Forwarded-For`/`X-User-Id` безусловно доверялись в `audit.py` и `ratelimit.py`. **Закрыт в итерации 71:** XFF только при `TRUST_FORWARDED_FOR=true`; актор — из `request.state.user` (JWT) или admin-сессии, `X-User-Id` больше не читается |
| KI-065 | **Closed** | High | auth, deploy | `AUTH_COOKIE_SECURE=false` и dev-пароль БД могли уехать в prod. **Закрыт в итерации 71:** prod-валидатор требует `AUTH_COOKIE_SECURE=true` и случайный `POSTGRES_PASSWORD`; prod-compose задаёт cookie-флаг и требует пароль через `${POSTGRES_PASSWORD:?…}` |
| KI-066 | **Closed** | High | api, deploy | `/v1/health` всегда отдавал 200. **Закрыт в итерации 68:** `/v1/live` (процесс) и `/v1/ready` (БД/Redis/Stockfish) с 503 при неготовности; prod healthcheck переключён на `/ready` |
| KI-067 | **Closed** | High | api | **Закрыт в итерации 68:** обработчики `RequestValidationError`/`StarletteHTTPException` → `{"detail","code"}`, эхо `X-Request-Id`; `/v1/ingest` использует доменные ошибки; SPA 404 — JSON |
| KI-068 | **Closed** | High | api, billing | **Закрыт в итерации 68:** `IdempotencyMiddleware` (Redis SET NX EX, TTL 24 ч, subject + SHA256 ключа), `Idempotent-Replayed: true`; SSE-маршруты исключены |
| KI-069 | **Closed** | High | observability | **Закрыт в итерации 68:** `app/logging_config.py` — `structlog` + `JSONRenderer`/`ProcessorFormatter`, уровень из `Settings.log_level`, `trace_id` из contextvars |
| KI-070 | **Closed** | High | ci | **Закрыт в итерации 68:** `pytest --cov=app --cov-fail-under=80` + артефакт `coverage.xml`; фактическое покрытие 90% |
| KI-071 | **Closed** | High | web | **Закрыт в итерации 69:** `web/src/schemas.ts` + `requestJson`/`requestVoid`; все JSON-ответы и SSE-события валидируются Zod, битый ответ → `ApiError code=invalid_response`; лишние поля сохраняются (`z.looseObject`) |
| KI-072 | **Closed** | High | web, a11y | **Закрыт в итерации 69:** roving tabindex и стрелки в `MoveList`, slider-роль и стрелки в `EvalGraph`, глобальные Arrow/Home/End, skip-link, focus trap/Escape в модалке и меню, `lang` документа, focus-ring и `prefers-reduced-motion` |
| KI-073 | **Closed** | High | web | **Закрыт в итерации 69:** таймауты JSON/refresh/SSE-connect/idle, retry с backoff для GET/429/5xx, откат оптимистичного сообщения чата; jsdom + Testing Library, 6 компонентных тестов, `test:coverage` (baseline 43%, цель 60 — KI-074) |
| KI-079 | **Closed** | High | ci, release | Workflow `ci.yml` не запускался на тег (`on.push` без `tags`), поэтому `publish-docker` не работал. **Закрыт:** добавлен `tags: ["v*"]`; тег `v1.6.0` переставлен, job `publish-docker` — success, образ в GHCR |
| KI-078 | **Closed** | Med | tests, auth | `test_login_timing_does_not_reveal_email_existence` флейкует под параллельной нагрузкой: медианы dummy-Argon2id расходятся. **Закрыт в итерации 74:** 21 сэмпл на ветку, прогрев ×2, чередование порядка веток; структурная гарантия — unit-тест одинаковых параметров Argon2id у dummy и реального хеша |
| KI-077 | **Closed** | Low | tests | Тесты с глобальным состоянием (`test_admin_exports`/`test_export_jobs`) падали при остатках правок от real E2E в общей dev-БД. **Закрыт в итерации 73:** выборка изолирована точным `date_from`/`date_to` сида (`CLUB_DAY`/`GM_DAY`, `2020-05-05` для jobs), `test_engine_cache::cleanup` чистит кэш перед проверкой |
| KI-076 | Open | High | deploy, infra | T-123: фактический деплой на VPS и живая проверка reverse SSH-туннеля не выполнены — в среде нет хоста/SSH-доступа/ключей Selectel; код и гайд готовы (`BackendRouter`, `DEPLOYMENT_GPU_TUNNEL.md`) |
| KI-075 | **Closed** | Med | web, a11y | `react-chessboard` рендерил клетки как безымянные `role="button"`. **Закрыт в итерации 72:** собственный рендер доски с `aria-label` у каждой клетки (`e4 — белая пешка`), SVG-слой стрелок и pointer-drag; `.board-wrap` больше не исключается из axe-скана |
| KI-074 | **Closed** | Med | docs, web, ci | **Закрыт в итерации 70:** PROMPT_CURRENT/ARCHITECTURE/USER_GUIDE/README синхронизированы, coverage `web/src` **71.74%** (порог 60%), axe-скан `web/e2e/a11y.spec.ts`, `X-Request-Id` эхо на 429/503 в `TraceMiddleware`; CHANGELOG получает релизную секцию при выпуске |

Всего: **79** (Open: 10, Closed: 69). KI-062…KI-074 зарегистрированы по итогам аудита best practices 2026-11-29 (отчёт `docs/development/reports/v1.5.0/AUDIT-BEST-PRACTICES.md`), решение Владельца получено. **KI-057 и KI-062 закрыты в итерации 67 (T-139); KI-017 и KI-066…KI-070 — в итерации 68; KI-071…KI-073 — в итерации 69; KI-063…KI-065 закрыты в итерации 71 (SSRF/доверие заголовкам/prod-секреты); KI-075 закрыт в итерации 72 (собственный рендер доски); KI-077 закрыт в итерации 73 (изоляция выборки в тестах экспорта); KI-078 закрыт в итерации 74 (устойчивый timing-тест логина); KI-007, KI-010 и KI-012 закрыты в итерации 75 (low-KI батч); KI-013 закрыт в итерации 76 (TCP-транспорт движка); KI-015 закрыт в итерации 77 (атомарный rate limit); KI-001, KI-002, KI-003 и KI-006 закрыты в итерации 78 (триаж); KI-016 закрыт в итерации 79 (публичный UUID партии).** KI-001…009 — итерация 1 (T-006); KI-010…012 — итерация **KI-034 закрыт — итерация 66 (T-032b):** `analysis_hash` главной линии и фактов входит в `prompt_hash`; для комментария целой партии семантический fallback отключён (только exact), добавлен флаг `use_cache` для обхода кэша.
2 (T-007); KI-013, KI-014 — итерация 3 (T-008); KI-014 закрыт, KI-015…018 — итерация 4 (T-009); KI-018 закрыт, KI-019, KI-020 — итерация 5 (T-010/T-011); KI-020 закрыт, KI-021, KI-022 — итерация 6 (T-012/T-013); KI-022 закрыт, KI-023, KI-024 — итерация 7 (T-014/T-015); KI-025, KI-026 — итерация 9 (T-017); KI-027…029 — итерация 12 (T-021b/T-022); KI-008, KI-009, KI-024…028 закрыты, KI-030 — итерация 14 (T-023); KI-021 закрыт, KI-031, KI-032 — итерация 17 (T-029/T-031); KI-031/KI-032 закрыты, KI-033 — итерация 18 (T-033/T-035); KI-033 закрыт, KI-034 — итерация 19 (T-032); KI-035 — итерация 20 (T-036); KI-035 закрыт, KI-036…038 — итерация 24 (T-041); KI-030 (прогресс без обучения) и KI-039/KI-040 — итерация 25 (T-104/T-036b); KI-036, KI-037, KI-038, KI-039 закрыты, +KI-041…045 — итерация 26; **KI-043 и KI-045 закрыты, +KI-046…048 — итерация 27; KI-046, KI-047 и KI-051 закрыты, +KI-049, KI-050 — итерация 28; KI-048 закрыт (retention), +KI-052 — итерация 29; KI-050 закрыт, +KI-053 — итерация 31; KI-041 и KI-053 закрыты, +KI-054, KI-055 — итерация 32; KI-054 и KI-055 закрыты, +KI-056, KI-057 — итерация 33; +KI-058 — итерация 34 (T-106); KI-058 закрыт — итерация 35 (v1.0.0: PDF/чат/ошибки API на en); +KI-059 — итерация 40 (billing/Stripe live не проверен)**; **KI-030 закрыт — итерация 48 (LoRA 3B 2.87/10 и 7B 3.33/10 против zero-shot 4B 4.40/10; возврат к 4B, пересборка golden dataset с DeepSeek — T-104b); +KI-060 — итерация 48 (языковой дрейф LoRA 7B)**. **KI-060 частично исправлен — итерация 49 (CJK-детектор в `semantic.py`, retry/вырезание в сервисе, `build_gold_dataset_v2.py` с DeepSeek; полное закрытие — после переобучения 7B)**. **KI-061 восстановлен как Closed, KI-060 обновлён — итерация 52 (формат обучения = формат инференса; v3-PGN 3.67/10, CJK 0.00% (0/3); KI-061 закрыт, KI-060 остаётся Open)**. **Итерация 53: SSE-фильтр комментария (`CjkStreamBuffer`) — иероглифы не попадают в `delta`; KI-060 остаётся Open (chat-SSE, диапазон U+4E00–9FFF, v4 500+)**. **Итерация 57: тот же фильтр вынесен в общий `app/streaming.py` и подключён в chat-SSE (`app/chat/streaming.py`), legacy cache-hit очищается — стриминговый остаток KI-060 закрыт; KI-060 остаётся Open (переобучение 7B, диапазон U+4E00–9FFF, полный v4-eval 500+)**. **Итерация 65: KI-030 окончательно закрыт — v4 3B на 489 чистых записях дала 2.60/10 против 3.60/10 у 7B на шумных; для 7/10 нужны 7B+чистые данные и GPU 12+ ГБ VRAM.**

---

## KI-001 · Closed · Low · infra, dev-env

**Симптом (исторический).** `docker compose up -d postgres redis` падал:
`127.0.0.1:6380` уже опубликован контейнером `ticket-redis` другого проекта.

**Причина.** Общий dev-хост, конфликт хостовых портов.

**Закрыт в итерации 78.** Репозиторий уже поддерживает настройку:
`docker-compose.yml` публикует `"127.0.0.1:${REDIS_PORT:-6380}:6379"`,
`.env.example` и `GETTING_STARTED.md` описывают `REDIS_PORT`/`REDIS_URL`,
локально используется `6381`. Проверено: `REDIS_PORT=6381 docker compose
config` → `published: "6381"`. Канон 6380 сохранён для CI/чистых машин;
в прод-стеке Redis наружу не публикуется.

## KI-002 · Closed · Low · api, dev-env

**Симптом (исторический).** `uvicorn app.main:app --port 8000` не
стартовал: порт занят контейнером другого проекта.

**Причина.** Общий dev-хост, конфликт хостовых портов.

**Закрыт в итерации 78.** Порт API задаётся аргументом `--port`
(локальный стенд — `8010`), а Vite читает `VITE_API_PROXY`:
`web/vite.config.ts` проксирует `/v1` и `/auth` на `apiTarget`, README и
GETTING_STARTED документируют запуск
`VITE_API_PROXY=http://127.0.0.1:8010 pnpm --dir web dev`. Коду больше
ничего не требуется; освобождение 8000 — локальная опция.

## KI-003 · Closed · Low · db, migrations

**Симптом.** После `alembic downgrade base` расширение `vector` остаётся
установленным в БД.

**Причина.** `downgrade` миграции `b802598c3778` намеренно не делает
`DROP EXTENSION vector`: расширение — свойство базы, а не схемы; в общей
БД им могут пользоваться другие схемы, а `DROP EXTENSION ... CASCADE`
удалил бы чужие объекты.

**Закрыт в итерации 78 (won't fix).** Это осознанное поведение, а не
дефект: `downgrade base` возвращает схему `public` к «нет таблиц» и
удаляет тип `level`, а расширение остаётся доступным другим схемам. Для
полностью чистой БД используется `docker compose down -v` (описано в
GETTING_STARTED). Автоматически удалять расширение в Alembic небезопасно.

---

## KI-004 · Open · Low · api, typing

**Симптом.** `mypy app`:

```
app/api/v1/health.py: error: Call to untyped function "from_url" in typed context
```

**Причина.** `redis-py` 5.3 поставляет `py.typed`, но `Redis.from_url`
в inline-типах остаётся без аннотаций (upstream-пробел). Стабы
`types-redis` 4.6 не помогают: они описывают redis 4.x и не знают
`aclose`.

**Обход / текущее поведение.** В `app/api/v1/health.py` узкий
`# type: ignore[no-untyped-call]` с комментарием; `types-redis` удалён из
dev-зависимостей.

**План закрытия.** Убрать ignore, когда redis-py аннотирует `from_url`
(проверять при обновлении `redis`).

---

## KI-005 · Open · Low · tests

**Симптом.** `pytest -q` печатает:

```
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is
deprecated; install `httpx2` instead.
```

**Причина.** Starlette 1.x предупреждает о смене HTTP-клиента в
`TestClient`; текущий `httpx` 0.28 ещё поддерживается.

**Обход / текущее поведение.** На результат не влияет: тесты проходят,
warning показывается в summary.

**План закрытия.** Перейти на `httpx2`/обновить Starlette при следующем
плановом обновлении зависимостей (не раньше Фазы 1).

---

## KI-006 · Closed · Low · engine, env

**Симптом (исторический).** На чистой машине `GET /v1/health` →
`stockfish: {"status": "error", "detail": "stockfish binary not found"}`.

**Причина.** Бинарник Stockfish (79 МБ) не коммитится и не ставится
автоматически на Windows.

**Закрыт в итерации 78.** Установщик уже реализован в
`scripts/install_stockfish.py`: определяет ОС/архитектуру, скачивает
официальный ассет `sf_17.1` (zip/tar, AVX2), безопасно распаковывает в
`bin/stockfish`, проверяет UCI-рукопожатие и прописывает `STOCKFISH_PATH`
в `.env`; поддерживает локальный архив и `--json`. Документация —
`README.md` и `docs/development/GETTING_STARTED.md`; 17 unit-тестов
(`tests/unit/test_install_stockfish.py`) проходят. CI по-прежнему ставит
пакет `apt-get install stockfish` и задаёт `/usr/games/stockfish`.

**Остаток.** Скрипт скачивает AVX2-сборку: на CPU без AVX2 бинарник
падает с «нелегальной инструкцией», и установщик сообщает об этом
(автоподбор SSE4.1 не реализован).

---

## KI-007 · Closed · Low · docs

**Симптом (исторический).** `README.md` в таблице стека указывал «Vite 8»,
«Vitest 4», «Tailwind CSS 4», «@xyflow/react 12», хотя `web/package.json`
содержал Vite 6 / Vitest 2 и не содержал Tailwind/xyflow.

**Причина.** README описывал целевой стек, а bootstrap-пакет — фактический.

**Закрыт в итерации 75.** Проверено: таблица стека соответствует
`web/package.json` — React 19, Vite 6, TypeScript, `react-chessboard`
5.12.1, `chess.js`, `react-i18next`, Zustand, Vitest 2; упоминаний
Vite 8 / Vitest 4 / Tailwind / xyflow в README нет. Продуктовые
зависимости добавлялись по мере реализации UI (T-019…T-022), поэтому
документ и факт сошлись без отдельной правки.

---

## KI-008 · Closed · Med · ci, web

**Симптом.** CI-шаг `pnpm test -- --passWithNoTests` всегда зелёный, даже
если фронтенд-тестов нет; `pnpm --dir web test` локально завершается
`exit=1` («No test files found»).

**Причина.** Фронтенд-тестов не было: UI-компонентов не было (T-019 —
только скелет). Шаг в CI добавлен авансом.

**Решение (T-019/T-026).** Добавлены Vitest-тесты чистых функций
(`board.test.ts`, `format.test.ts`) — **14 passed**. В CI шаг заменён на
`pnpm test` без `--passWithNoTests`; `pnpm/action-setup` обновлён до
pnpm 12.

**Доказательство.** `pnpm --dir web test` → `2 passed (14)`;
`pnpm --dir web typecheck` и `pnpm --dir web build` — без ошибок.

---

## KI-009 · Closed · Low · docs

**Симптом.** `README.md` ссылался на документы, которых ещё нет:
`docs/user_guide/USER_GUIDE.md`, `docs/user_guide/ASSISTANT_LEVELS.md`,
`docs/qa/MANUAL_TESTING_GUIDE.md`, `docs/development/ARCHITECTURE.md`,
`docs/development/v0.1/DESIGN_V010.md`.

**Причина.** Эти документы относились к T-026 (документация MVP) и
T-019/DESIGN — их создание было запланировано позже.

**Решение (T-026).** Созданы `USER_GUIDE.md`, `ASSISTANT_LEVELS.md`,
`MANUAL_TESTING_GUIDE.md`, `ARCHITECTURE.md`; README и `docs/README.md`
обновлены, ссылки проверены (0 битых). Ссылка на незавершённый
`DESIGN_V010.md` убрана из README; в `docs/README.md` он остался в
«планируемых» без битой ссылки.

**Доказательство.** Скрипт проверки относительных ссылок по 6 документам —
`broken 0`; `docs/README.md` содержит все созданные документы.

---

## KI-010 · Closed · Low · tests

**Симптом.** Тесты лежали в двух схемах: `tests/test_health.py`,
`tests/test_models.py` — плоско в корне `tests/`, а новые тесты — по
структуре `RULES.md` §4.3 (`tests/unit/`, `tests/integration/`).

**Причина.** Первые тесты появились до фиксации структуры в RULES.

**Закрыт в итерации 75.** `test_health.py` перенесён в
`tests/integration/test_health.py` (использует `TestClient`);
`test_models.py` разделён по уровню: метаданные без БД —
`tests/unit/test_schema_metadata.py` (12 тестов), ORM на живой
PostgreSQL — `tests/integration/test_schema_db.py` (1 тест).
В корне `tests/` остались только `conftest.py` и `__init__.py`.

**Остаток.** В исторических отчётах и CHANGELOG старые имена файлов
сохранены как факт на момент итерации — это не документация текущего
состояния.

---

## KI-011 · Open · Med · ingestion

**Симптом.** `ParsedGame.eco_code` равен `None` для партий без заголовка
`[ECO]`, если ходы не попали в курируемую таблицу префиксов
(`app/ingestion/eco.py`, ~50 записей). Детект транспозиций ограничен
повторением одной и той же позиции внутри партии
(`find_position_repeats`); «транспозиция относительно теории» (другой
порядок ходов, приводящий к известной позиции дебюта) не работает.

**Причина.** `python-chess` не поставляет базу ECO: в нём нет ни
каталога ECO, ни opening book. Полная классификация требует внешних
данных (полиглот-книга `.bin`, датасет ECO или API Lichess), которых в
проекте пока нет.

**Обход / текущее поведение.** Двухступенчатая схема: заголовок `[ECO]`
→ курируемая таблица префиксов → `None`. `None` означает «не знаю»,
догадка по первому ходу не подставляется. Таблица покрывает популярные
дебюты (Ruy Lopez, Sicilian, French, Caro-Kann, Nimzo, KID, Grünfeld,
QGD, Slav, English и др.).

**План закрытия.** T-017 (RAG/ingest): подключить полиглот-книгу или
офлайн-каталог ECO, заменить таблицу полноценным классификатором,
добавить детект транспозиций относительно книги. Тогда таблицу удалить,
тесты `test_eco_*` переписать на новый источник.

---

## KI-012 · Closed · Med · ingestion

**Симптом.** `parse_pgn("1. e4 e5 2. Zz9 *")` возвращал партию из
**двух** ходов без единой ошибки: `python-chess` останавливает разбор на
токене, который не является валидным SAN, и молча отбрасывает остаток
movetext-а. Для ingest-а это опаснее, чем явная ошибка: партия
«тихо укорачивается», и анализ идёт по неполным данным.

**Причина.** Поведение парсера `chess.pgn.read_game`: нераспознанный
токен не попадает в `game.errors` (в отличие от нелегального, но
корректного по форме хода — например `1. e5` даёт `IllegalMoveError`).

**Закрыт в итерации 75.** Перед `read_game` выполняется
`_ensure_movetext_fully_understood`: из текста убираются заголовки,
`{...}`-комментарии, `;`-комментарии и `%`-строки, затем проверяется,
что movetext полностью покрыт токенами `chess.pgn.MOVETEXT_REGEX`,
номерами ходов (`1.`, `1...`) и суффиксами `+`/`#`. Непокрытый
фрагмент → `InvalidPgnError` с именем токена. `xfail`-маркер с
`test_parse_pgn_unknown_token_is_rejected` снят; добавлены
parametrized-проверки, что комментарии, варианты, `1.e4`, NAG,
результат и `]` внутри заголовка не отвергаются.

**Остаток.** Валидатор намеренно строгий: экзотические расширения
(`e.p.`, нестандартные аннотации вне комментариев, `%`-escape внутри
movetext) будут отвергнуты как неизвестные токены — для ingest-а это
безопаснее молчаливого обрыва.

---

## KI-013 · Closed · Low · engine, infra

**Симптом.** `STOCKFISH_HOST` / `STOCKFISH_PORT` в настройках и сервис
`stockfish` в `docker-compose.yml` (профиль `engine`, UCI-over-TCP) были,
но `EngineService` их игнорировал: при заданном `STOCKFISH_HOST` и
отсутствующем локальном бинарнике выбрасывался `EngineNotFoundError`.

**Причина.** Был реализован только запуск локального процесса
(`asyncio.create_subprocess_exec`); TCP-транспорт — отдельная работа
(сокет, таймауты подключения, закрытие).

**Закрыт в итерации 76.** Транспорт вынесен в
`app/engine/transport.py`: `LocalUciTransport` (subprocess) и
`TcpUciTransport` (`asyncio.open_connection`, порт по умолчанию 5000).
`EngineService` выбирает транспорт по `STOCKFISH_HOST`, UCI-сессия
(handshake, `go`, таймауты, перезапуск) общая. `EnginePool` получает TCP
автоматически: каждое соединение `socat ... fork` даёт свой процесс
Stockfish. Тесты — `tests/unit/test_engine_transport.py`: локальный
эмулятор UCI-сервера проверяет handshake, MultiPV-ответ, `id name`,
connection refused и EOF; локальный транспорт — отсутствие бинарника.

**Остаток.** Библиотека `stockfish` (py) по-прежнему не используется: она
не отдаёт PV-линии и управляемые таймауты. Её удаление — отдельная
косметическая задача; TCP-режим от неё не зависит. Healthcheck не делает
живой TCP-probe (`tcp-mode (not probed)`) — проверка доступности остаётся
на деплое/мониторинге.

---

## KI-014 · Closed · Med · engine, api

**Симптом.** `analyze_game_moves` на уровне «клуб» анализирует **каждую**
позицию (`N + 1` поисков по ~1 с). Для партии из 40 ходов это ≈ 41 с, а
SPEC §9 требует `/v1/analyze` ≤ 30 с (уровень «клуб»).

**Причина.** Оценка «до/после» берётся из отдельных поисков движка (по
одному на позицию). Это самый точный, но и самый дорогой способ; пула
движков и кэша не было.

**Решение (T-009).** `app/engine/pool.py` — `EnginePool`: 4 независимых
процесса Stockfish + очередь свободных (`asyncio.Queue`), анализ всех
позиций параллельно через `asyncio.gather`. Каждый процесс имеет свой
wall-clock бюджет `movetime`, поэтому время ≈ `ceil(N / pool_size) × 1 с`.

**Доказательство.** `tests/integration/test_api_analyze.py`:
партия `example.pgn` (53 полухода) на уровне «club» через `/v1/analyze` —
**14 646 мс** (лимит 30 000 мс), тест падает при превышении SLA. Полный
прогон тестов — 26 с вместе с этим тестом.

**Остаточное ограничение.** Для партий длиннее ~160 полуходов 30 с
не гарантируются (линейный рост) — вынесено в KI-017.

---

## KI-015 · Closed · Low · api, infra

**Симптом.** Если Redis недоступен, rate limiting **пропускал** запросы
(fail-open). Кроме того, окно ставилось отдельным `EXPIRE` после `INCR`:
если процесс умирал между ними, ключ оставался без TTL и блокировал
клиента навсегда.

**Причина.** Осознанный размен: недоступность кэша не должна ронять
анализ партии. Гонка `INCR`/`EXPIRE` — цена двух вызовов вместо
транзакции/скрипта.

**Закрыт в итерации 77.** `RedisRateLimiter.hit` выполняет один `EVAL`
Lua-скрипта: `INCR`, затем `TTL`; при `TTL < 0` (ключ без срока после
старого сбоя) ставит окно заново. Возвращаемый TTL используется в
`Retry-After`, поэтому клиент видит фактический остаток окна, а не всегда
полные 60 с. Fail-open остаётся дефолтом (доступность анализа важнее), но
появился `RATE_LIMIT_FAIL_CLOSED=true` → 503 `rate_limit_unavailable` с
`Retry-After: 5` для SLA-сценариев. Тесты: атомарный вызов, лечение ключа
без TTL, фактический TTL, fail-open и fail-closed.

**Остаток.** Fail-closed не включает «бюджет пропуска N запросов» — при
недоступном Redis защищённые ручки отвечают 503 до восстановления. Это
осознанно: частичный пропуск снова открыл бы флуд.

---

## KI-016 · Closed · Low · api

**Симптом.** В ответе `/v1/analyze` `analysis_id` был строкой с числовым
`games.id` (`"16"`), тогда как в постановке ожидался UUID.

**Причина.** В схеме SPEC §4 у `games` не было публичного идентификатора;
отдельную колонку в T-009 не вводили, чтобы не менять схему вне задачи.

**Закрыт в итерации 79.** Миграция `b7c8d9e0f1a2` добавляет
`games.public_id UUID NOT NULL DEFAULT gen_random_uuid()` с UNIQUE.
`/v1/analyze` возвращает его в `analysis_id`, `GET /v1/games` — в
`GameListItem.id`, `GET /v1/games/{id}` отдаёт его же. Внутренний
`games.id` остаётся для связей и служебных запросов. Все входные ссылки
(`/v1/games/{id}`, `analysis_id` в `/v1/commentary`, `/v1/chat` и SSE)
принимают UUID или legacy числовой id: нормализация — в
`app.auth.access.normalize_game_ref`, поиск — `get_accessible_game`.
Фронтенд передаёт `analysis_id` строкой (без `Number()`), история
открывает `/analysis/<uuid>`. Тесты для очистки получают внутренний id
через `tests/integration/game_refs.py`.

**Остаток.** Legacy числовой id остаётся доступен владельцу/админу для
обратной совместимости со старыми ссылками; полностью убрать его можно
после миграции клиентов и отдельного срока deprecation.

---

## KI-017 · Closed · Low · api, engine

**Симптом.** SLA «≤ 30 с» проверен на 53 полуходах (14.6 с). Для партии
из 160+ полуходов на «клубе» время ≈ `N/4` секунд и выходит за 30 с;
никакого бюджета времени на запрос нет.

**Причина.** Пул даёт линейное ускорение, но стоимость растёт с длиной
партии; адаптации глубины/`movetime` под оставшийся бюджет не реализовано.

**Обход / текущее поведение.** Для длинных партий клиент может выбрать
уровень `beginner` (0.2 с/позиция → 53 полухода ≈ 3 с) или ждать дольше.
Ограничение зафиксировано, а не спрятано.

**План закрытия.** Бюджет запроса (`deadline_ms`): при приближении к
лимиту снижать `movetime`/глубину для оставшихся позиций, либо считать
`delta` только по критическим ходам (кандидат — T-011/T-023). Плюс кэш по
`fen_hash` (`retrieval_cache` уже в схеме).

**Закрыт в итерации 68 (T-137).** `app/engine/budget.py` планирует
`depth/movetime` до старта волн пула; `deadline_ms` приходит из настроек или
тела запроса, ответ несёт `engine_wall_time_ms/deadline_ms/budget_exceeded`,
метрики — `engine.analyze.latency` и `engine.analyze.deadline_exceeded`.
Бенчмарк 200 полуходов: 7.3 с при бюджете 30 с.

---

## KI-018 · Closed · Low · db

**Симптом.** При сохранении партии `moves.multipv` остаётся `NULL`:
PV-линии лучшего хода (и альтернативы) не пишутся в БД, хотя колонка есть
в схеме SPEC §4. `engine_depth` при этом заполняется.

**Причина.** `MoveAnalysis` не нёс MultiPV-линии наружу (это внутренний
результат движка); сохранять «всё, что посчитали» в T-009 не требовалось.

**Решение (T-010).** В `MoveAnalysis` добавлено поле `lines: list[EngineLine]`
(альтернативы позиции **до** хода), а `/v1/analyze` сохраняет их в
`moves.multipv` как JSONB-массив словарей (`multipv`, `depth`, `score_cp`,
`mate`, `move_uci`, `pv`).

**Доказательство.** Интеграционный тест `test_analyze_example_pgn_meets_sla_and_persists`
проверяет, что у каждого из 53 ходов `multipv` непустой, содержит до 3
линий (уровень `club`) и `multipv[0].pv` непуст. Отдельная проверка на
короткой партии через API: 6 ходов × 3 линии.

**Побочный эффект.** JSONB растёт (~1–3 КБ на ход). Для 53 ходов — порядка
100 КБ на партию; при необходимости PV можно укорачивать (кандидат в T-017).

---

## KI-019 · Closed · Med · motifs

**Симптом.** Детектор мотивов (`app/motifs/detector.py`) — набор эвристик,
а не анализ: нет SEE, «вилка» ищется только по прямым атакам фигуры,
«слабое поле» — только рядом с королём и при ≥ 4 пешках. DoD T-010 в
`TODO.md` требует recall ≥ 80% на 20 тестовых позициях — такой набор не
размечен, поэтому метрика **не измерена**.

**Причина.** Для recall нужен эталон (ручная разметка мотивов или датасет
аннотаций); в итерации 5 сделаны эвристики + тесты на 13 характерных
позициях, а не оценка полноты.

**Обход / текущее поведение.** Тесты фиксируют срабатывание каждого типа
на подобранных позициях и проход по 20 позициям реальной партии; на всей
партии детектор видит `king_safety` 35, `weak_square` 45, `passed_pawn` 10,
`pin` 10, `open_file` 7, `fork` 2, `open_diagonal` 2.

**Прогресс (итерация 64, шаг 2).** Добавлен упрощённый SEE:
`is_piece_hanging(board, square)` считает фигуру выигрываемой, если она
атакована и либо не защищена, либо самая дешёвая атакующая фигура дешевле
цели (пешка=1, конь/слон=3, ладья=5, ферзь=9 по существующей `_VALUE`).
На нём построены:

* мотив `hanging_piece` — ценные фигуры соперника (не пешки, не король),
  которые можно выиграть; до двух самых ценных, importance 3/4/5;
* фильтр `fork`: вилка срабатывает, только если хотя бы одну
  не-королевскую цель можно выиграть по SEE; две защищённые равные
  фигуры больше не считаются вилкой.

Это закрывает «нет SEE» из симптома, но **recall/precision на размеченных
20 позициях по-прежнему не измерены** — статус остаётся Open (частично).

**План закрытия.** Разметить 20 позиций (эталон: список ожидаемых мотивов),
измерить recall/precision, откалибровать пороги. Кандидат — T-023
(тестовый набор) или отдельная подзадача T-010a.

**Закрыт в итерации 70 (T-136).** `tests/fixtures/motif_benchmark.json` —
26 размеченных позиций (3 фазы, positives/negatives, включая защищённые
фигуры и вилку без выигрыша); `app/motifs/benchmark.py` +
`scripts/benchmark_motifs.py`; CI-тест `test_motif_benchmark.py` с порогом
precision/recall 80%. Факт: `hanging_piece` 100%/100% (10 TP, 0 FP),
`fork` 100%/100% (7 TP, 0 FP). Отчёт — `reports/MOTIF_BENCHMARK.md`.
Не измеряются `mate_threat`/`winning_capture` без `multipv` и влияние
`MAX_MOTIFS=6` — зафиксировано в отчёте.

---

## KI-020 · Closed · Low · policy

**Симптом.** Policy «новичка» отбрасывает ходы, оставляющие фигуру под
боем, и ранний вывод ферзя. Это эвристика без статической оценки: любая
жертва (например, `Bxf7+` с последующим матом) отбрасывалась как «зевок»,
если формально фигура остаётся под боем и не защищена.

**Причина.** Нет SEE и нет проверки «после жертвы есть мат/сильная атака»;
дешёвая проверка «бьют и не защищают» даёт ложные отбраковки в тактических
позициях.

**Решение (T-012).** В `_choose_beginner` добавлен первый шаг: линия с
`EngineLine.mate > 0` (мат в свою пользу) возвращается **до** любых
фильтров — жертва, ведущая к мату, разрешена всегда. Отрицательный мат
(получаем мы) фильтры не обходит.

**Доказательство.** Тесты `test_beginner_allows_early_queen_when_it_mates`,
`test_beginner_allows_hanging_piece_when_it_mates`,
`test_beginner_does_not_bypass_filters_for_losing_mate`.

**Остаток.** Полноценный SEE (жертва без мата, но с выигрышем) не сделан;
`brilliant` по-прежнему не выставляется — это T-011/Т-023-долг, отдельного
KI не заводим: фильтр «зевков» применяется только к top-3 и только для
`beginner`.

---

## KI-021 · Closed · Low · llm

**Симптом.** LLM-адаптер возвращает `tokens_in`/`tokens_out`, но не считает
`cost_usd`: колонка `commentaries.cost_usd` (T-016) оставалась `NULL`.

**Причина.** Цен нет в настройках: у локальной LM Studio стоимость нулевая,
у DeepSeek цены меняются и зависят от модели/периода. Зашивать константы в
код — гарантированно устаревшие цифры.

**Решение (T-031, итерация 17).** В `Settings` добавлены облачные
(`LLM_PRICE_IN/OUT_USD_PER_1M`, иллюстративные DeepSeek) и локальные
(`LLM_LOCAL_PRICE_*`, 0) цены. `OpenAICompatibleClient` считает
`LLMUsage.cost_usd` через `app.finops.compute_cost_usd`, пишет его в
OTel-спан и в `commentaries.cost_usd` (включая SSE-оценку). Прайс остаётся
конфигом, а не константой в коде.

**Остаток.** Пер-модельный прайс-лист и фиксация цены на момент вызова —
T-031b (`system_settings`/`llm_calls`).

---

## KI-022 · Closed · Low · llm, infra

**Симптом.** Первый запрос к LM Studio после простоя идёт **≈ 12 с**
(загрузка модели в память), тёплые ответы — 0.9–1.3 с. На коротких тестах
разница выглядит как «медленная LLM».

**Причина.** LM Studio грузит веса при первом обращении к модели; это
свойство локального рантайма, а не нашего клиента.

**Решение (T-014).** В lifespan приложения (`app/main.py`) запускается
фоновая задача `warmup_local_llm()` (`app/llm/warmup.py`): короткий
промпт в локальную модель при старте. Задача best-effort, ошибки
логируются и не ломают старт, при остановке отменяется.

**Доказательство.** Живой запуск приложения: `llm_warmup_ok elapsed_ms=934`
(модель уже была загружена), задача завершилась `True`, старт/стоп чистые.
Юнит-тесты `tests/unit/test_warmup.py` — 3 шт. (успех, ошибка провайдера,
закрытие собственного клиента).

**Остаток.** Если LM Studio не запущена на момент старта, прогрев просто
упадёт в лог; первый запрос после её запуска снова будет холодным.

---

## KI-023 · Closed · Med · llm, validator

**Симптом.** Валидатор (T-015) проверяет только **легальность** SAN-ходов.
Он не проверяет, что модель правильно приписала оценку, мотив или «лучший
ход» конкретному полуходу. Пример из живого прогона (итерация 7): модель
пишет «движок рекомендует Qe7 вместо e4» — ходы легальны, но атрибуция
рекомендации может не совпадать с пакетом фактов.

**Причина.** Семантическая проверка требует сопоставления утверждений
текста с фактами (JSON-пакетом), а не только доски. Это отдельный
NLI/rule-слой, которого пока нет.

**Обход / текущее поведение.** Промпт жёстко требует «не менять оценки» и
«использовать только ходы из пакета», а валидатор отбрасывает выдуманные
ходы. Оценки в тексте остаются на ответственности промпта. В итерации 16
добавлен узкий фильтр: одиночная клетка (`e1`, `a4`), нелегальная во всех
позициях партии, больше не считается ходом — иначе фразы «король на e1»
давали ложный 502. Семантическая проверка атрибуции по-прежнему не
сделана.

**Прогресс (итерация 37).** Добавлен семантический слой
`app/commentary/semantic.py`: утверждения «фигура X на поле Y» и
«связка фигуры Z» (RU+EN) сверяются с позициями партии и PV-линиями
движка; неверное утверждение ведёт к retry с подсказкой, а на последней
попытке offending-предложения вырезаются вместо 502. Флаг
`SEMANTIC_VALIDATION_ENABLED`. Остаётся открытой **атрибуция оценок,
мотивов и «лучшего хода»** к полуходам, а также геометрия связки и
привязка утверждения к конкретному полуходу (утверждение валидно, если
верно хотя бы в одной позиции партии).

**Прогресс (итерация 64, шаг 1).** Атрибуция **оценок и матов** добавлена:
`extract_evaluation_claims` находит знаковые оценки (`[+-]\d+\.\d+`,
включая unicode-минус) и «мат в N» (RU/EN). `validate_semantic_claims`
принимает `analyses` и сверяет числа с `MoveAnalysis`:
`eval_before`/`eval_after`/`PV score_cp` нормализуются к точке зрения
белых, допуск — **±0.5 пешки** (`EVAL_TOLERANCE_PAWNS`), мат — по
совпадению `abs(mate_after)`/`abs(line.mate)`. Расхождение попадает в
`semantic_problems` наравне с «фигурой на поле»: retry с подсказкой, на
последней попытке предложение вырезается. Заодно сегментация предложений
научилась не резать десятичные дроби (`+0.20`), иначе `strip_invalid_claims`
не мог удалить фразу с оценкой. Тесты: 18 unit + 3 integration.

**План закрытия.** Осталось: атрибуция мотивов и «лучшего хода» к
конкретному полуходу, геометрия связки, привязка утверждения к позиции
(сейчас достаточно совпадения хотя бы в одной позиции) и метрика «доля
верных атрибуций» на 30–50 партиях.

**Закрыт в итерации 70 (T-135).** `extract_attribution_claims` (RU/EN)
привязывает `fork`/`pin`/`hanging_piece` и «лучший ход» к номеру полухода
(в т.ч. из предыдущего предложения абзаца); проверка идёт по
`MoveAnalysis.motifs`, `best_move_san` и `lines[0].pv`; вне диапазона
анализов утверждение не наказывается. Отдельный unit-тест на 5
замороженных партиях: FP ≤5% (факт 0%). 10 unit + 3 integration
(retry/strip). Геометрия связки остаётся эвристикой (зафиксировано).

---

## KI-024 · Closed · Low · llm

**Симптом.** Локальная `qwen/qwen3-4b-2507` генерирует ≈ **9 ток/с**:
комментарий на ~500 токенов занимает **≈ 54 с** (замер итерации 7), при
этом анализ партии движком — ≈ 15 с.

**Причина.** CPU/слабая GPU на dev-машине; модель 4B и так выбрана как
компромисс между скоростью и качеством (8B-версия ещё медленнее, см.
итерацию 6).

**Обход / текущее поведение.** Таймаут LLM поднят до 120 с, `max_tokens`
ограничен 1024. Для интерактива комментарий лучше отдавать стримом (SSE)
или генерировать в фоне.

**Решение (T-032).** Внедрён SSE-стриминг (`/v1/commentary/stream` и
`/v1/chat/stream`): первые чанки приходят через 1–2 с, клиент показывает
«печатную машинку», а не ждёт 30–120 с. Скорость генерации не изменилась,
но воспринимаемая задержка больше не блокирует UI.

**Остаток.** Для реального снижения времени нужен GPU/8B-профиль; это
Backlog, не блокер.

---

## KI-025 · Closed · Med · rag

**Симптом.** RAG использует **хеш-заглушку** `HashEmbedder` (bag-of-words,
1024 измерения, эмбеддинг по FEN), а не семантические эмбеддинги. Поиск
находит точные/почти точные позиции, но не «похожие по смыслу» аннотации.

**Причина.** `bge-m3` требует `sentence-transformers` + torch; единственная
embedding-модель в LM Studio (`text-embedding-nomic-embed-text-v1.5`) имеет
768 измерений, а колонка была `vector(1024)`.

**Решение (T-031).** Добавлен `LMStudioEmbedder` (OpenAI-совместимый
`/v1/embeddings`, 768, L2-нормализация, проверка размерности); колонка
мигрирована на `vector(768)` (`d2e3f4a5b6c7`), 102 партии переиндексированы
(`scripts/reembed_annotated.py`). `HashEmbedder(768)` — только fallback
для тестов/CI (`EMBEDDING_PROVIDER=hash`).

**Доказательство.** `vector_dims(embedding)=768`, 0 NULL-эмбеддингов;
unit-тесты LMStudioEmbedder с MockTransport; retrieval-тесты зелёные.

---

## KI-026 · Closed · High · api, security

**Симптом.** `POST /v1/ingest` — административная операция (запись в базу
RAG), но не требует аутентификации. Любой, кто достучался до API, может
загружать произвольные PGN и засорять/перезаписывать базу аннотаций.

**Причина.** JWT/роли появятся в Фазе 5 (T-019+); в итерациях 1–9 API
анонимный. Эндпоинт защищён только rate limiting (10 запросов/мин на IP).

**Обход / текущее поведение.** На dev-машине API слушает loopback; в
production за reverse-proxy эндпоинт нужно закрыть или включить
аутентификацию до открытия наружу.

**Решение (T-031).** `POST /v1/ingest` защищён зависимостью
`verify_admin_key`: заголовок `X-Admin-Token`, сравнение с
`ADMIN_API_KEY` через `secrets.compare_digest` (constant-time). Без
заголовка/с неверным токеном — 401, без настроенного ключа — 503.

**Остаток.** Это общий админ-токен, а не JWT с ролями; полноценный
RBAC — T-028 (Phase 7).

---

## KI-027 · Closed · Med · docs, process, web

**Симптом.** Постановка итерации 12 ссылается на завершённые итерации 10–11,
`TODO.md` с задачей T-021b и скрипт `scripts/ingest_pgn.py`. Фактически в
checkout: `git log` заканчивается коммитом T-017 (итерация 9), в `TODO.md`
нет T-021b, каталога `scripts/` нет, `web/src/App.tsx` — скелет без
T-019/T-020/T-021a. Из-за этого пункт DoD «T-021 закрыта полностью»
недостижим в этом состоянии репозитория.

**Причина.** Рабочая копия отстаёт от состояния, в котором готовилась
постановка: коммиты итераций 10–11 (React-скелет, загрузка PGN, панель
комментария) отсутствуют. Проверить это можно только по истории Git —
uncommitted-изменений нет.

**Обход / текущее поведение.** Итерация 12 выполнена в объёме, который не
зависит от пропавшего UI: сброс БД, CLI-ingest, `PATCH
/v1/commentaries/{id}` (T-021b) и `POST /v1/chat` (T-022, серверная часть).
`T-021` помечена `[~]`: серверная часть закрыта, UI-панель и SSE — нет.
Создан `scripts/ingest_pgn.py` заново.

**Решение (T-031/T-032).** Восстановлены UI-фичи: `react-chessboard`
5.12.1 (`<Chessboard options={{position}} />`), `chess.js`
`history({verbose:true})` для FEN, `react-i18next` RU/EN, Zustand-стор с
persist в `sessionStorage`; добавлены `GET /v1/games/{id}`,
`LMStudioEmbedder(768)`, SSE. `scripts/ingest_pgn.py` уже был.

**Остаток.** `TODO.md` T-020 помечена `[~]` (нет графа/Playwright), но
функционально UI восстановлен.

---

## KI-028 · Closed · Med · api, llm

**Симптом.** `POST /v1/chat` отвечает одним JSON после полной генерации, без
SSE. На dev-машине локальная модель тратит 12–31 с на ответ (замеры
итерации 12), поэтому UI будет «молчать» всё это время. История диалога не
хранится: каждый вопрос — независимый запрос по `analysis_id`.

**Причина.** В итерации 12 реализован контракт из постановки — JSON
`{"reply", "tokens_used"}` и валидация полного текста. Валидатор проверяет
ходы на доске после генерации, поэтому потоковая отдача потребовала бы
отдельного протокола «буферизуй → проверь → отдай» и клиента.

**Обход / текущее поведение.** Ответ синхронный; для длинных ответов
таймаут LLM поднят до 120 с. Фронтенд-чат (T-022) в этом checkout
отсутствует (KI-027).

**Решение (T-032).** `POST /v1/commentary/stream` и
`POST /v1/chat/stream` (sse-starlette) отдают `meta` → `delta`* →
`done|error`; итоговый текст проверяется SAN-валидатором, нелегальные
ходы → `event: error` без записи. Фронтенд читает `ReadableStream` и
показывает текст через «печатную машинку».

**Остаток.** История чата между запросами не хранится (каждый вопрос
независим); таблица `chat_messages` — Phase 7.

---

## KI-029 · Closed · High · db, dev-env

**Симптом.** `python scripts/ingest_pgn.py` падал:
`asyncpg.exceptions.InvalidPasswordError: password authentication failed for
user "chess"`, хотя `POSTGRES_PASSWORD=chess_dev_password` в `.env` и в
`docker-compose.yml`.

**Причина.** Том `ai-chess-annotator_pg_data` был создан раньше с другим
паролем (или другим набором ENV). PostgreSQL применяет `POSTGRES_PASSWORD`
только при инициализации пустого `PGDATA`; существующий кластер продолжает
требовать старый пароль. Порт `5434` при этом публикуется текущим
контейнером, поэтому «конфликт портов» был вторичным симптомом.

**Решение (итерация 12).** Полный сброс состояния:

```bash
docker compose down -v
docker compose up -d postgres redis
# дождаться healthy
alembic upgrade head
```

**Доказательство.** `docker compose down -v` удалил контейнеры и тома
`pg_data`/`redis_data`; после `up -d` оба сервиса `healthy`; `alembic
upgrade head` применил `b802598c3778`, `alembic check` — «No new upgrade
operations detected»; ingest загрузил 102 партии без ошибок авторизации.

**Остаток.** При смене пароля на существующем томе нужно либо менять пароль
внутри PostgreSQL, либо снова пересоздавать том — это документировано в
`GETTING_STARTED.md` (кандидат в T-026).

---

## KI-030 · Closed · Med · llm, prompts

**Симптом.** LLM-as-judge (T-023, 5 партий × `club`/`gm`) даёт среднюю
оценку ниже порога 7/10: **5.19/10** (9 из 10 комментариев; 1 `club` не
сгенерировался из-за 503). Фактическая точность — самая слабая шкала:
**4.78**, полезность — 5.22, стиль — 5.56; по уровням `club` — 3.25/4.00/
4.25, `gm` — 6.00/6.20/6.60. Судья отмечает перепутанные номера полуходов,
неверную атрибуцию «лучшего хода» и выдуманные оценки.

**Причина.** Локальная `qwen/qwen3-4b-2507` генерирует ~9 ток/с, а пакет
фактов на 50+ полуходов содержит ~2.5–3.5k prompt-токенов; на длинных
партиях ответ не укладывается в production-таймаут. Модель также путает
атрибуцию оценок: валидатор проверяет легальность, но не смысл (KI-023).
`gm` иногда предлагает ходы вне пакета и после двух retry получает 502.

**Обход / текущее поведение.** Все показанные варианты легальны (SAN-
валидатор), выдуманные ходы отбрасываются. Релиз v0.1.0 **не
блокируется** решением итерации 14; ограничение зафиксировано в
`docs/development/reports/LLM_EVAL.md`. Для оценки использован таймаут
300 с; production-дефолт 120 с (см. KI-024).

**Прогресс итерации 16 (2026-10-29).** Гипотеза «сократить пакет» проверена
на 5 партиях. Первый вариант (конкретные few-shot `12... c6`, `18. Bg5`)
ухудшил результат до **3.00** и дал 1/5 `502`: 4B-модель копировала ходы
из примеров (`Qxg5`, `Bg5`, `c6`). Примеры переписаны без SAN; V2 дал
**3.80** — без прироста. V3 с однозначными правилами стороны/оценки/
рекомендации и топ-3 без PV дал **4.40** по полному пакету (было 3.83):
факт. точность 3.25 → 4.00, полезность 4.00 → 4.40, стиль 4.25 → 4.80;
5/5 комментариев без `502`, prompt-токены ≈ 3.4k → 1.9k. Порог 7/10 не
достигнут; прирост ограничен атрибуцией у 4B-модели (KI-023).

**Прогресс итерации 25 (2026-10-29).** Собран полный LoRA-пайплайн
(T-104): `scripts/export_dataset.py` выгружает `edits` в схему
`system → user → assistant` (system — `app/prompts/<level>.txt`),
`scripts/train_lora.py` реализует реальный SFT (peft/transformers, QLoRA
4-bit, r=16/alpha=32/q_proj,v_proj, 3 эпохи, lr=2e-4, маскирование лосса
только на assistant), `LORA_ADAPTER_PATH` учитывается в
`Settings.lora_model`/`app/llm/factory.py` (только существующий адаптер),
инструкция — `docs/development/reports/LORA_TRAINING.md`. **Обучение не
выполнялось:** на машине нет NVIDIA GPU/CUDA и `torch`/`peft` (сценарий
DoD T-104 — каркас + инструкция). Прироста качества нет, KI-030 оставался
**Open**; достижимость 7/10 через LoRA — гипотеза, а не гарантия (см.
KI-039 о дизайне SFT-пары).

**Решение (итерация 48, 2026-11-02).** Проведён полный цикл
«обучение → инференс → оценка» на двух LoRA-адаптерах:
`chess-annotator-3b` (база Qwen2.5-3B) и `qwen-7b-tokenizer` (Qwen2.5-7B).
Оба прогона стабильны: **5/5** генераций, **0** ошибок `502`, среднее
время **≈ 10 с** на комментарий.

| Модель | Средняя | Факт. точность | Полезность | Стиль | Объяснения |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Qwen3-4B zero-shot (baseline, V3) | **4.40** | 4.00 | 4.40 | 4.80 | н/д |
| `chess-annotator-3b` (LoRA 3B) | **2.87** | 2.20 | 2.80 | 3.60 | 40% (2/5) |
| `qwen-7b-tokenizer` (LoRA 7B) | **3.33** | 2.80 | 3.40 | 3.80 | 40% (2/5) |

7B лучше 3B (+0.46), но обе модели хуже zero-shot 4B (−1.07 и −1.53).
Судья отмечает выдуманные лучшие ходы, путаницу сторон и **смешанный
китайский текст** у 7B — признаки переобучения на узком и шумном
golden-датасете.

**Вывод.** Исследование проведено. LoRA на 3B и 7B не дала прироста
(2.87 и 3.33 против 4.40). Выявлено переобучение и языковой дрейф.
Причина: шум в golden-датасете (генерация на той же 4B) и нехватка
данных. Возвращаемся к базовой 4B модели. Использование 3B/7B-адаптеров
в продакшене нецелесообразно. Требуется пересборка золотого датасета с
помощью более умной модели (например, DeepSeek) для T-104b.

**Финальное закрытие (итерация 65, 2026-11-08).** Проверена v4 — 3B
LoRA/PEFT на **489 чистых записях DeepSeek** (экспорт в GGUF, обучение на
AMD GPU с **8 ГБ VRAM**, loss ≈ 0.5). Результат — **2.60/10** против
**3.60/10** у v3 (7B на шумных данных), same-sample на 5 замороженных
партиях. Исследование завершено. **Выявлена корреляция: 7B+шумные (3.60)
> 3B+чистые (2.60). Для пробития 7/10 требуется 7B+чистые данные
(ожидает GPU с 12+ ГБ VRAM).** Причина провала 3B — недостаточная ёмкость
(переобучение, loss 0.5), а не качество данных: data-centric подход
требует достаточной ёмкости модели. Пайплайн обучения/экспорта на AMD и
8 ГБ VRAM подтверждён и переиспользуется для 7B.

**Доказательство (v4).** `docs/development/reports/LLM_EVAL.md` (таблица
v3 vs v4 из `scripts/compare_evals.py`), сырые оценки —
`llm_eval_results_v4.json` и `llm_eval_results_v3.json`; 5/5 партий
оценены, 0 ошибок, CJK 0.00% у обеих версий.

**Доказательство (итерация 48).** `docs/development/reports/LLM_EVAL.md` (сравнение
3B/7B/baseline); исторические сырые оценки 7B были в
`llm_eval_results.json` (5 записей, модель `qwen-7b-tokenizer`, 0 ошибок).
После итерации 65 канонический `llm_eval_results.json` — v4, baseline v3
сохранён в `llm_eval_results_v3.json`; пер-партийные оценки 3B/7B остаются
в таблицах отчёта.
`pytest tests/unit/test_prompts.py` — **56 passed**;
`pytest tests/unit/test_llm.py` — **26 passed**; `ruff check .` —
`All checks passed!`.

**Исторический план (до итерации 65; актуальное решение — выше).**
1. Few-shot примеры в `club.txt`/`club_en.txt` очищены от конкретных
   ходов и фигур (итерация 48); при пустом пакете фактов добавлена явная
   инструкция «не выдумывать ходы/фигуры». Это устраняет один из
   триггеров галлюцинаций, но не заменяет 4B/7B.
2. Пересобрать golden dataset более сильной моделью (DeepSeek) и
   переобучить 7B (T-104b); целевой ориентир — не ниже baseline 4B
   (4.40/10), а не только порог 7/10.
3. KI-060: языковой дрейф (китайский текст) у 7B — отдельный KI;
   добавить детектор CJK/кириллицы в eval и валидатор.
4. Расширить eval до 30–50 партий и закрыть KI-023 (атрибуция оценок).

---

## KI-031 · Closed · Med · api, finops, security

**Симптом.** Дневной лимит токенов зависит от тира `free`/`pro`, а тир
брался из заголовка `X-User-Tier`. Любой клиент мог прислать
`X-User-Tier: pro` и получить лимит 500 000 вместо 50 000.

**Причина.** Публичный API пока без JWT/ролей (Фаза 5/T-028); сервер не
знает, кому доверять. IP-адрес тоже подделывается через
`X-Forwarded-For`, если приложение стоит не за доверенным прокси.

**Решение (T-033, итерация 18).** Заголовки `X-User-Tier`/`X-User-Id`
больше не читаются. Тир — только `pro` для IP из `PRO_IPS` (CSV), иначе
`free`. `X-Forwarded-For` учитывается только при
`TRUST_FORWARDED_FOR=true`, то есть за явно настроенным прокси; иначе
берётся адрес сокета. Тест `test_user_tier_header_is_ignored`
подтверждает, что подделка игнорируется.

**Остаток.** JWT-тир (`sub`/`role`) — T-028/T-031b; до этого `PRO_IPS`
должен быть статическим белым списком доверенных адресов.

---

## KI-032 · Closed · Med · prompts, admin, infra

**Симптом.** `reset_prompt_cache()` очищал кэш только в текущем
процессе. При `uvicorn --workers N` правка в админке обновляла промпт
лишь у того воркера, который обработал POST.

**Причина.** In-memory кэш + отсутствие pub/sub.

**Решение (T-029, итерация 18).** `app/prompts/pubsub.py`: канал
`prompts_updates`, watcher в `lifespan`, публикация после commit в
`PromptAdmin.after_edit_committed`. Локальный `reset_prompt_cache`
выполняется всегда; при недоступном Redis publish логирует warning и
приложение работает в однопроцессном режиме. Тесты:
`tests/unit/test_prompt_pubsub.py`; smoke — `ITERATION-18_prompt_audit_smoke.log`.

**Остаток.** TTL 60 с как страховка от потерянного сообщения — T-029b.

---

## KI-033 · Closed · Med · audit, admin

**Симптом.** Аудит правки промпта писался в `after_edit_committed`, то
есть **после** commit самой правки и в отдельной транзакции. Если запись
аудита падала, правка промпта уже была сохранена, а событие терялось.

**Причина.** `starlette-admin` коммитит транзакцию до вызова
`after_edit_committed`; вставить аудит в ту же транзакцию без обхода
`DBSessionMiddleware` нельзя.

**Решение (итерация 19).** Аудит перенесён в `PromptAdmin.after_edit`:
он вызывается **до** commit, использует `request.state.session` и пишет
`audit_logs` в той же транзакции, что и `prompts`. При сбое
`append_audit` исключение уходит в `_render_edit`, ответ становится 4xx,
`DBSessionMiddleware` откатывает и правку, и аудит. Тесты:
`test_after_edit_writes_audit_in_same_session`,
`test_after_edit_propagates_audit_failure`; smoke
`ITERATION-19_prompt_audit_smoke.log` (action `prompt.update`, chain OK).

**Остаток.** Для injection аудит по-прежнему отдельная best-effort
транзакция: запрос завершается 422, и откатывать нечего. Это осознанно.

---

## KI-034 · Closed · Med · cache, llm

**Симптом.** Semantic-поиск кэша идёт по FEN первого ключевого момента
(комментарий) или финальной позиции (чат) и `prompt_hash` из
уровня/модели/системного промпта/style/question. В `prompt_hash` нет
ходов партии, поэтому две разные партии с близким FEN (< 0.05) и
одинаковым стилем могут получить один и тот же текст. Для комментария
это особенно рискованно: текст может упоминать ходы чужой партии.

**Причина.** Схема из постановки использует `fen_hash`/`fen_embedding` и
`prompt_hash`, но не `analysis_hash` всей партии. Exact-хит безопасен
(`fen_hash+level+prompt_hash`), semantic — эвристика.

**Решение (T-032b, итерация 66).** `app/cache/semantic.py` получил
`analysis_hash(parsed, analyses)` — sha256 нормализованной главной линии
(SAN + FEN старта/финала) и пакета фактов (ply, ходы, оценки, лучший ход,
классификация); он добавляется в `make_prompt_hash` пятым полем. Ключ
комментария стал `fen_hash + analysis_hash + level + prompt_hash`, при этом
схема БД не менялась. `lookup()` получил флаг `allow_semantic`: комментарий
целой партии (`/v1/commentary`, `/v1/commentary/stream`) ищется только
точным совпадением, эмбеддер на чтении не вызывается; чат сохраняет
векторный fallback (вопрос/история уже в `prompt_hash`). В теле запросов
`/v1/commentary`, `/v1/commentary/stream`, `/v1/chat`, `/v1/chat/stream`
добавлен `use_cache: bool = True` — обход чтения и записи для eval.

**Доказательство.** `tests/unit/test_cache_isolation.py` (транспозиции с
одинаковым финальным FEN дают разные `analysis_hash`; exact-only lookup не
вызывает эмбеддер) и `tests/integration/test_commentary_cache_isolation.py`
(две партии с идентичным FEN получают разные тексты, `llm.calls == 2`,
второй ответ не помечен как кэш). Полный регресс — `pytest -q` зелёный.

**Остаток.** Для чата семантический поиск оставлен включённым: он
ограничен точным `prompt_hash` (включая `selected_ply`, вопрос и историю),
но при желании может быть отключён отдельной настройкой. Redis hot-слой и
метрики hit/miss (часть T-032b) остаются в backlog — этот KI они не
блокируют.

---

## KI-035 · Closed · High · web, api

**Симптом.** `GET /v1/games?limit=20` возвращал последние партии всех
пользователей: id, имена, турнир, уровень. Отдельного владельца у
`games` не было, auth/JWT не внедрён (T-028). Страница `/history`
показывала этот глобальный список, то есть любой клиент мог перебрать
чужие партии и открыть `/analysis/:id`.

**Причина.** MVP без пользовательских аккаунтов: `games.user_id`
существовал, но никогда не заполнялся; `GET /v1/games/{id}` был
публичным по id.

**Решение (KI-035, итерация 24 / T-041).**

- **JWT-аутентификация:** `app/auth/` (passlib/bcrypt + python-jose),
  `POST /auth/register|login|refresh`, `GET /auth/me`; access 15 мин,
  refresh 7 дней; зависимости `get_current_user` / `require_admin`.
- **Схема (миграция `c7d8e9f0a1b2`):** `users.role` (enum `admin_role`:
  user/admin/auditor), `is_active`, `password_hash`, `last_login_at`;
  `commentaries.user_id`, `edits.user_id`; индексы
  `ix_games_user_id_created`, `ix_users_role`, `ix_commentaries_user_id`,
  `ix_edits_user_id`.
- **Изоляция:** `POST /v1/analyze` пишет `games.user_id = current_user.id`;
  `GET /v1/games` — только свои (admin — все, legacy NULL-owner — только
  admin); `GET /v1/games/{id}` — чужой id неотличим от несуществующего
  (404); `POST /v1/commentary(/stream)` и `POST /v1/chat(/stream)` —
  проверка доступа к партии **до** любого вызова LLM; `PATCH
  /v1/commentaries/{id}` — проверка владельца и `edits.user_id`;
  `commentaries.user_id` заполняется и для SSE-стрима.
- **Usage:** аутентифицированный admin/auditor → tier `pro`, user →
  `free`, subject `user:{id}`; анонимно — прежний IP-путь.
- **Фронтенд:** `/login` (вход/регистрация), токены в `localStorage`,
  Bearer-заголовок + single-flight refresh на 401, route guard, профиль и
  «Выйти» в шапке.

**Доказательство.** `tests/unit/test_auth.py` (24) +
`tests/integration/test_auth_api.py` (15, real auth) — регистрация/вход/
refresh/me, 401/403/409/422. `tests/integration/test_data_isolation.py`
(11) — матрица доступа user A/user B/admin для list/get/commentary/chat/
patch, legacy NULL-owner только admin, 401 анонимно.
`tests/integration/test_usage_roles.py` (4) — роли и тиры. Полный suite:
382 passed, 1 skipped, 1 xfailed. Живой smoke (uvicorn + curl):
register 201, login 200 (`access_token`, `refresh_token`), `GET /v1/games`
с токеном 200 `[]`, без токена 401 `unauthorized`,
`POST /v1/analyze` без токена 401. Фронтенд: 36 тестов, `tsc --noEmit`
exit 0, `vite build` 99 модулей.

**Остаток.** Ограничения вынесены в KI-036 (пин bcrypt), KI-037 (нет
отзыва refresh/2FA/email-верификации; токены в `localStorage`), KI-038
(бюджеты токенов пока по IP). `/admin` по-прежнему использует отдельную
парольную сессию, а не JWT.

---

## KI-036 · Closed · Low · deps, auth

**Симптом.** `passlib` 1.7.4 несовместим с `bcrypt>=4.1` (модуль
`bcrypt.__about__` удалён): при первом хешировании passlib падает с
`ValueError: password cannot be longer than 72 bytes` в
`detect_wrap_bug`/`_load_backend_mixin`.

**Причина.** passlib давно не обновлялся и не поддерживает новую
версию bcrypt; bcrypt 5.0 также ужесточил проверку длины входа.

**Обход / текущее поведение.** В `pyproject.toml` зафиксирован
`bcrypt>=4.0,<4.1` (см. комментарий рядом с `passlib[bcrypt]`);
`app/auth/passwords.py` дополнительно проверяет 72-байтный лимит до
вызова passlib.

**План закрытия.** Перейти на поддерживаемую связку: `pwdlib[argon2]`
или `argon2-cffi` (DESIGN_ADMIN_AND_OPS §4.1 предполагает Argon2id;
постановка итерации 24 требовала passlib+bcrypt). После перехода —
миграция существующих bcrypt-хешей при первом успешном входе.

**Закрыт в итерации 26.** `passlib` и `types-passlib` удалены из
`pyproject.toml`; пароли — Argon2id (`argon2-cffi`, `$argon2id$…`).
`verify_and_update` проверяет legacy `$2b$`-хеши через `bcrypt.checkpw` и
возвращает новый Argon2id-хеш, `/auth/login` перезаписывает
`users.password_hash` в той же транзакции + лог `password_rehashed`.
bcrypt остаётся зависимостью только для этой миграции — KI-042, после
конвертации всех хешей её можно удалить. Тесты: argon2-roundtrip,
rehash-параметров, bcrypt→argon2 на живом логине, 8..256 символов.

---

## KI-037 · Closed · Med · auth, security

**Симптом.** JWT-аутентификация есть, но у неё нет управляемого
жизненного цикла: refresh-токены не отзываются (jti не хранится),
смены пароля/выхода «на всех устройствах» нет; access/refresh лежат в
`localStorage` (риск XSS-кражи); нет верификации email и сброса
пароля; отдельного лимита попыток входа по email нет (только общий
IP-rate-limit 10/мин на `/auth/login`).

**Причина.** Итерация 24 закрывала уязвимость KI-035 (отсутствие
изоляции данных) минимальным JWT-слоем; token denylist, email-flow и
httpOnly-cookie — отдельный объём.

**Обход / текущее поведение.** Access живёт 15 минут, refresh — 7 дней;
logout только чистит клиентское хранилище. Пароли — bcrypt (см. KI-036).
`/admin` по-прежнему использует отдельную парольную сессию
(`ADMIN_PASSWORD`), а не JWT.

**План закрытия.** Таблица `refresh_tokens`/`jti` denylist в Redis,
`POST /auth/logout`, ротация refresh с обнаружением повторного
использования; httpOnly+Secure cookie либо BFF; лимит попыток по
(email, IP); верификация email и сброс пароля; SSO — T-118.

**Закрыт в итерации 26 (в объёме cookie/denylist).** Refresh-токен больше
не возвращается в JSON: `/auth/login` и `/auth/refresh` кладут его в
HttpOnly-cookie (`SameSite=Lax`, `Path=/auth`, `Secure` при
`AUTH_COOKIE_SECURE=true`, `Max-Age` = TTL refresh); access живёт в памяти
фронтенда, `localStorage` для токенов не используется, все fetch идут с
`credentials: "include"`, на 401 — single-flight refresh по cookie.
Добавлен `POST /auth/logout`: `jti` refresh уходит в Redis
`refresh_denylist:<jti>` (TTL до `exp`), cookie очищается, повторное
использование отозванного токена → 401. Ротация refresh теперь также
отзывает предыдущий `jti` (защита от replay). Denylist fail-open при
недоступном Redis — осознанно и задокументировано. Остаток (2FA, email-
верификация, сброс пароля, отзыв всех сессий) — KI-041.

---

## KI-038 · Closed · Med · finops, auth

**Симптом.** После внедрения JWT лимиты токенов всё ещё считаются по
IP: `TokenBudgetMiddleware` и `request_subject`/`request_tier` в
`app/finops.py` не смотрят на пользователя; `/v1/users/me/usage`
показывает лимит по роли, а списывается бюджет по IP. Пользователь за
NAT/общим IP делит лимит с другими; админ/аудитор получает «pro» только
в ответе usage.

**Причина.** FinOps-слой (T-031) проектировался до JWT (KI-031):
`X-User-Tier`/`PRO_IPS` — временная замена ролей.

**Обход / текущее поведение.** Дневные лимиты free/pro по-прежнему
работают, но на IP-субъект. В тестах бюджет отключён
(`TOKEN_BUDGET_ENABLED=false`).

**План закрытия.** T-031b/T-041: брать `sub`/`role` из проверенного JWT в
middleware (или из `request.state.user`), субъект `user:<id>`, tier из
роли; durable-агрегаты `usage_daily` и месячные бюджеты по
пользователю/организации.

**Закрыт в итерации 26.** `app/finops.py` получил общий JWT-aware
резолвер: при валидном access-токене (подпись/exp, без запроса в БД)
субъект — `user:{id}`, tier из claim `role` (`admin`/`auditor` → `pro`,
`user` → `free`); анонимно/битый токен — прежний IP + `PRO_IPS`
(KI-031). `TokenBudgetMiddleware` и `/v1/users/me/usage` используют один
резолвер, ключ Redis — `usage:<date>:user:<id>`; интеграционные тесты
проверяют изоляцию A/B с одного IP и реальный `used` в usage-endpoint.
Остаток: tier берётся из claim на момент выдачи токена (смена роли — после
refresh до 15 мин), durable-агрегаты — T-031b (KI-043 не связан).

---

## KI-039 · Closed · Med · llm, dataset

**Симптом.** SFT-пара из `edits` учит модель **переписывать** уже готовый
комментарий: `scripts/export_dataset.py` кладёт в `user` исходный ответ
модели (`edits.original_text`), а в `assistant` — принятую правку
(`edits.edited_text`). На инференсе же модель получает «пакет фактов», а
не черновик, поэтому целевая задача обучения не совпадает с целевой
задачей инференса. Для KI-030 (фактическая точность) такой адаптер может
дать меньше, чем SFT на `fact_sheet → commentary`.

**Причина.** Таблица `edits` (T-021b) хранит только пару
«оригинал → правка»; «пакет фактов», из которого сгенерирован
`original_text`, в датасет не попадает. Схема JSONL `schema_version=1`
(T-104, итерация 25) сохранила обратную совместимость с выгрузкой
итерации 19.

**Обход / текущее поведение.** Датасет валиден, обучение запускается, но
полученный адаптер (если его обучить на текущей схеме) — «редактор
комментариев», а не генератор из фактов. Оценка качества на инференсе
через `evaluate_llm.py` покажет, есть ли перенос.

**План закрытия.** До первого GPU-прогона решить один из вариантов:
(1) `schema_version=2`: в `user` — пакет фактов (`build_fact_package`),
в `assistant` — принятый комментарий (нужно сохранять пакет фактов при
генерации, миграция `commentaries`/`edits`); (2) принять
rewrite-постановку и подавать на инференсе «черновик модели + правка»;
(3) гибрид: отдельные adapter/промпт для rewrite-режима. После решения —
обучить на GPU (RunPod/Colab), прогнать `evaluate_llm.py` на 10–20
партиях и сравнить с baseline 4.40/10.

**Закрыт в итерации 26.** Выбран вариант (1): `scripts/export_dataset.py`
по умолчанию пишет `schema_version=2` — `system` (промпт уровня),
`user` = `build_fact_package(parse_pgn(game.pgn), load_analyses(...),
level)` (пакет фактов восстанавливается из `games`/`moves`/`motifs`),
`assistant` = `edited_text`; во вложенном `metadata` — id/commentary_id/
game_id/editor_id/level/model/created_at/fact_sheet_chars. Проблемные
записи (нет партии, битый PGN, нет анализа) пропускаются со статистикой.
`--schema-version 1` оставлен для сравнения (rewrite-семантика). 
`scripts/train_lora.py` поддерживает `{1,2}`, печатает распределение по
версиям, предупреждает о v1 и проверяет эвристику пакета фактов для v2.
`LORA_TRAINING.md` переписан под v2. Тесты: unit + интеграционный
seed→export→валидация. Обучение на GPU тогда не выполнялось (на тот момент
KI-030 был Open; 3B/7B-адаптеры обучены и отклонены в итерации 48).

---

## KI-040 · Closed · Low · tests, web, ci

**Симптом.** E2E-сценарии T-036b (итерация 25) в CI работают с
`page.route`-моками API: реальный FastAPI-backend в CI не поднимается,
поэтому контракт бэкенда (коды ответов, SSE, PATCH) проверяется только
интеграционными тестами pytest, а не сквозным браузерным прогоном.
Real-backend-режим (`E2E_REAL_BACKEND=1`) проверен локально (chromium,
5 passed), но требует Postgres/Redis/Stockfish/LLM и в CI не
автоматизирован.

**Причина.** Для реального E2E в CI нужны сервисы Postgres/Redis,
бинарник Stockfish и детерминированная LLM (локальная модель/LM Studio
недоступна); это отдельный объём инфраструктуры и времени прогона
(комментарий через LM Studio ~50–60 с на тест).

**Обход / текущее поведение.** Основной прогон — mocked (10 passed:
5 сценариев × chromium/mobile), быстрый и детерминированный. Моки
повторяют контракты `web/src/api.ts`; реальные контракты покрыты
pytest-интеграцией (`tests/integration/test_auth_api.py`,
`test_api_analyze.py`, `test_api_commentaries_patch.py`, `test_spa.py` и
др.).

**План закрытия.** Отдельный CI-job (или nightly) с `docker compose`
(Postgres/Redis/Stockfish) + uvicorn через `webServer` и stub-LLM
(детерминированный клиент в `app/llm/` только для тестового окружения)
либо прогон real-режима на self-hosted runner с GPU/LM Studio. До этого
real-режим остаётся ручной проверкой перед релизом.

**Закрыт в итерации 70 (T-140).** CI-job `e2e-real` (Postgres/Redis/Stockfish
+ `tests/fixtures/stub_llm.py` + uvicorn) прогоняет auth/analyze/commentary/
history/chat на chromium; `AUTH_AUTO_VERIFY_EMAILS` (prod-guard) снимает
блокер verify. Локально подтверждено: auth/analyze/commentary/chat — 4
passed, history — 1 passed/1 skipped. Артефакты и логи API/stub при падении
загружаются в CI.

---

## KI-041 · Closed · Low · auth, security

**Симптом.** В итерации 26 закрыт основной объём KI-037 (HttpOnly-cookie,
denylist, logout, отзыв при ротации), но управление жизненным циклом
аккаунта осталось неполным: нет 2FA, верификации email, сброса пароля,
«выйти на всех устройствах», отдельного лимита попыток по email; парольная
форма `/admin` — legacy fallback с единым `ADMIN_PASSWORD`, не БД-паролем.

**Причина.** Итерация 26 закрывала техдолг KI-036…039 в объёме DoD
(куки, denylist, роли в admin); email-flow/2FA/SSO — отдельный объём.

**Решение (итерация 32).**
- Миграция `dcf1da1421cd`: `users.is_verified` (`server_default=true` —
  legacy/админские учётки не теряют доступ; регистрация пишет `false`).
- `app/email/sender.py`: `EmailSender` Protocol + `MockEmailSender`
  (outbox + structlog-ссылка); SMTP — отдельная реализация.
- `POST /auth/register` → письмо `email_verify`; `GET /auth/verify-email`
  → `is_verified=true`; `/v1/analyze` и `/v1/commentary` для
  неподтверждённых → 403 `email_not_verified` (admin/auditor — bypass).
- `POST /auth/forgot-password` (202 без enumeration) и
  `POST /auth/reset-password`: Argon2id-хеш, одноразовый токен, глобальный
  отзыв refresh.
- `POST /auth/logout-all`: Redis `revoked_before:<user_id>` (Unix-ms);
  `/auth/refresh` сравнивает `iat_ms`/`issued_at` и отвечает 401 для всех
  токенов, выпущенных до отзыва.
- Тесты: `tests/integration/test_auth_ki041.py` (8),
  `tests/unit/test_email_sender.py` (5), юнит-тесты global revocation в
  `tests/unit/test_auth.py`.

**Остаток.** Frontend-страницы verify/reset и logout-all закрыты в
итерации 33 (KI-055); 2FA/TOTP, SSO, лимит попыток по (email, IP),
реальный SMTP-провайдер и resend-verification — KI-056. Смена пароля
не отзывает уже выданные access-токены (живут до 15 мин) — стандартное
поведение JWT. Legacy-форма `/admin` с `ADMIN_PASSWORD` остаётся.

---

## KI-042 · Open · Low · deps, auth

**Симптом.** `bcrypt>=4.1` остаётся в зависимостях проекта, хотя новые
пароли хешируются Argon2id: bcrypt нужен только для проверки legacy
`$2a$`/`$2b$`/`$2y$`-хешей. Пока в БД есть хотя бы один bcrypt-хеш,
удаление зависимости сломает вход такого пользователя.

**Причина.** Миграция «на лету» при успешном логине: нет способа
перехешировать пароль пользователя, который не заходит.

**Обход / текущее поведение.** `verify_and_update` при bcrypt-хеше
возвращает Argon2id-хеш, `/auth/login` сохраняет его; событие
`password_rehashed` в structlog позволяет отслеживать прогресс. После
одноразовой миграции (скрипт с доступом к паролям невозможен) или
принудительного сброса паролей зависимость `bcrypt` удаляется.

**План закрытия.** Метрика/запрос «сколько `password_hash` начинается с
`$2`», период наблюдения; после нуля — удалить bcrypt из
`pyproject.toml` и ветку `_verify_bcrypt`. Тест: хеш-пароли в БД
покрываются миграцией.

---

## KI-043 · Closed · Low · auth, security

**Симптом.** User-enumeration по времени ответа: для несуществующего
email `/auth/login` отвечает 401 почти мгновенно, для существующего
выполняется Argon2id (~десятки миллисекунд). По разнице можно определить,
зарегистрирован ли email.

**Причина.** `verify_and_update` вызывается только когда пользователь
найден; для отсутствующего — ранний `raise AuthError`.

**Обход / текущее поведение.** Сообщение об ошибке одинаковое
(«Неверный email или пароль»), rate limit 10/мин на `/auth/login|register`
снижает скорость перебора. Практическая эксплуатация ограничена.

**План закрытия.** При отсутствии пользователя выполнять проверку
фиктивного Argon2id-хеша (dummy verify) и возвращать тот же 401;
нормализовать тайминг на тесте с допуском. Опционально — общий лимит
попыток по (email, IP) — см. KI-041.

**Закрыт в итерации 27.** В `app/auth/passwords.py` добавлен
`DUMMY_PASSWORD_HASH` (Argon2id с параметрами `PasswordHasher()` по
умолчанию); `/auth/login` при ненайденном email выполняет
`asyncio.to_thread(verify_password, password, DUMMY_PASSWORD_HASH)` перед
тем же 401. Тесты: unit (dummy вызывается ровно с DUMMY_HASH) и
интеграционный тайминг (7+7 запросов, медианы **55.4 мс** для
существующего и **54.8 мс** для несуществующего, ratio 1.01 при пороге
≤2.0 и обе >5 мс). KI-041 (лимит попыток по email) остаётся.

---

## KI-044 · Closed · Low · dataset, export

**Симптом.** `scripts/export_dataset.py --schema-version 2` вызывал
`load_analyses` для каждой строки `edits`: несколько правок одной партии
означали повторное чтение/сборку анализа (N+1 запросов). Для сотен
правок приемлемо, для тысяч — заметно.

**Причина.** Экспорт идёт keyset-батчами по `edits`, а кэш
`game_id → analyses` не заведён (осознанно отложено в итерации 26 ради
простоты/тестируемости).

**Решение (T-130, итерация 63).** В `app/dataset/records.py` добавлен
`AnalysesCache`: словарь `game_id → list[MoveAnalysis]` живёт ровно одну
выгрузку (инвалидация не нужна — данные в рамках процесса не меняются).
Кэш используется двумя путями:

- `iter_export_records` (streaming `edits.jsonl` и фоновые `export_jobs`
  админки) создаёт кэш один раз на вызов и передаёт его в
  `build_export_record`;
- `scripts/export_dataset.py::_export_v2` создаёт кэш на весь экспорт и
  передаёт его в `_record_v2_or_skip`.

Пустой результат тоже кэшируется: у партии без анализа все её правки
пропускаются без повторных запросов в БД. `build_export_record` без
переданного кэша по-прежнему загружает анализ сам — одиночные вызовы и
тесты не сломаны.

**Доказательство.** `tests/unit/test_dataset_export_cache.py` (4):
3 правки одной партии → `load_analyses` вызван **1 раз** и для
`iter_export_records`, и для `_export_v2`; две разные партии → 2 вызова;
партия без анализа → 1 вызов на все 3 правки и 0 записей. Бенчмарк на
1000 правок не выделен в отдельный тест: кэш убирает повторные SQL-запросы
той же партии, а не меняет стоимость уникальных партий.

**Закрыт в итерации 63.** Остальное поведение экспорта (пропуски
`no_game`/`invalid_pgn`/`no_analysis`, JSONL v1/v2, статистика) не
изменено; регресс — `tests/unit/test_dataset_export.py` и
`tests/integration/test_dataset_export_v2.py`.

---

## KI-045 · Closed · Low · admin, security

**Симптом.** `AdminAuthProvider`/`AdminAuthGuard` пускают в `/admin`
роли `admin` и `auditor` одинаково: отдельного read-only режима для
auditor нет. Все views сейчас read-only, кроме редактирования промптов
(`PromptAdmin`), доступного обоим.

**Причина.** Итерация 26 закрывала T-028 в объёме «JWT-роли в admin»;
RBAC внутри views (auditor ≠ admin) — отдельный шаг, требующий
view-by-view политики и аудита мутаций.

**Обход / текущее поведение.** auditor видит те же данные, что admin;
изменять может только промпты (через `PromptAdmin`). Пользователь с ролью
`user` получает 403.

**План закрытия.** Разрешения по view/действию из `users.role`
(например, `auditor: read-only`, `admin: edit prompts`), аудит мутаций
(T-035), тесты на запрет edit для auditor.

**Закрыт в итерации 27.** `AdminAuthGuard` выставляет
`request.state.admin_role` (`admin`/`auditor`/`legacy`) и блокирует
**любые** небезопасные HTTP-методы auditor'а в `/admin/**` → 403
`admin_forbidden` («Auditor role is read-only»); role-aware hooks:
`PromptAdmin.can_edit` только для admin/legacy, `can_import=False`,
`can_export=False` для auditor, `_ReadOnlyModelView` без изменений.
Fallback роли без контекста — `auditor` (fail-closed). Тесты
(`tests/integration/test_admin.py`, 30): auditor GET /admin → 200,
GET edit → 403, POST edit/delete/action/import/inline-edit → 403,
БД не меняется; admin edit → 200/303+сохранение; user → 403; legacy
X-Admin-Token/парольная сессия — как admin. Остаток: legacy service-token
имеет полный write-доступ (рекомендация — деприкейт после перевода
автоматизации на JWT), blanket-запрет закрывает auditor'у и export;
разделение per-view ACL (например, auditor export) — при необходимости
точечно в guard.

---

## KI-046 · Closed · Low · observability, llm

**Симптом.** Durable-таблица `llm_calls` (T-030, итерация 27) покрывает не
все вызовы/поля: (1) прогрев локальной модели при старте
(`warmup_local_llm`) не оборачивается в `llm_call_context(operation=
"warmup")`, поэтому в `llm_calls` не попадает; (2) `commentary_id` всегда
NULL — комментарий генерируется до INSERT, id ещё неизвестен;
(3) `cache_hit` для ответов semantic cache не выставляется (recorder
всегда получает False от LLM-клиента — кэш отдаёт ответ без вызова LLM).

**Причина.** T-030 закрывался в объёме DoD (запись при generate/stream,
trace_id, admin view); warmup/связка с commentary_id/cache_hit — сервисные
доработки за пределами LLM-клиента.

**Решение (итерация 28, T-030/KI-046).**
* warmup обёрнут в `llm_call_context(operation="warmup")` → строка
  `operation=warmup` с provider/model/tokens/status;
* `app.llm.calls.attach_commentary_id()` после commit комментария делает
  best-effort UPDATE `llm_calls` по текущему `trace_id` (sync и SSE);
* cache-hit пути commentary/chat (sync+stream) вызывают
  `record_cache_hit()` → строка `cache_hit=true`, `provider="cache"`,
  `tokens=0`, `cost=0`, `latency_ms` = время lookup;
* всё покрыто тестами `test_llm_calls.py`, `test_llm_calls_api.py`,
  `test_warmup.py`; live-smoke: warmup-row `operation=warmup`, status=ok,
  tokens 16/4.

**Остаток.** Для semantic-cache-строки `operation` берётся из контекста
вызова (commentary/chat), отдельной метрики hit/miss в `llm_calls` нет —
по полю `cache_hit` их можно считать SQL-агрегатом.

---

## KI-047 · Closed · Low · observability

**Симптом.** Необработанные исключения (не `AppError`) в эндпоинте дают
500 **без** заголовка `X-Trace-Id`: в Starlette `ServerErrorMiddleware`
стоит снаружи пользовательских middleware, поэтому заголовок, который
добавляет `TraceMiddleware`, до такого ответа не доходит. Обработанные
ответы (404/422/429/доменные 4xx/5xx) заголовок имеют.

**Причина.** `X-Trace-Id` добавляется в `http.response.start` внутри
`TraceMiddleware`; `ServerErrorMiddleware` формирует собственный ответ
раньше.

**Решение (итерация 28).** App-level handler
`app.add_exception_handler(Exception, _unhandled_error_handler)`:
читает `request.state.trace_id` (его выставил TraceMiddleware до входа в
приложение), возвращает `500 {"detail": "Internal Server Error",
"code": "internal_error"}` с заголовком `X-Trace-Id`, пишет
`unhandled_exception` в structlog (path/method/trace_id/тип, без текста
исключения). `AppError` продолжает обрабатываться отдельным handler'ом.
Тест: `test_tracing.py::test_unhandled_500_has_trace_id_header`.

**Остаток.** Если исключение произошло до `TraceMiddleware` (например, в
самом первом middleware), `trace_id` может отсутствовать — тогда
заголовок не выставляется (handler не падает).

---

## KI-048 · Closed · Low · db, observability

**Симптом.** `llm_calls` (T-030) — обычная append-only таблица без
партиционирования/retention: при росте трафика она будет расти
неограниченно, нет 90-дневного удержания. Durable-агрегат `usage_daily`
добавлен в итерации 28 (T-031b), но партиций/retention для `llm_calls`
по-прежнему нет. Индексы BRIN/DESC уже есть, что сглаживает чтение
«последних вызовов».

**Причина.** Для MVP осознанно выбрана непартиционированная таблица:
партиционирование требует изменения ключа уникальности
(`trace_id, span_id, created_at`) и фоновой ротации.

**Решение (итерация 29).** `scripts/prune_llm_calls.py` удаляет строки
старше `LLM_CALLS_RETENTION_DAYS` (90 по умолчанию) **батчами**:
`DELETE FROM llm_calls WHERE id IN (SELECT id ... ORDER BY id LIMIT N)` в
цикле, commit на батч, пауза `--sleep-ms` между батчами; `--dry-run`,
`--max-batches`, `--json`, exit code 0/2. Запуск — cron/планировщик
(`GETTING_STARTED.md` §9.1). Тесты:
`tests/unit/test_prune_llm_calls.py`,
`tests/integration/test_prune_llm_calls.py`.

**Остаток.** Партиционирование по месяцу не сделано — вынесено в KI-052:
оно потребует сменить `UNIQUE (trace_id, span_id)` на
`(trace_id, span_id, created_at)` и пересоздать таблицу; для MVP
батчевого retention достаточно.

---

## KI-049 · Open · Low · finops, db

**Симптом.** Durable-агрегат `usage_daily` пишется из
`record_token_usage` в фоне (`asyncio.create_task`). Если процесс упадёт
между Redis-`INCRBY` и INSERT/COMMIT, дельта расхода не попадёт в БД;
после рестарта Redis-ключ потеряется, и `/v1/users/me/usage` покажет
заниженный расход. Месячная агрегация — ручной
`scripts/aggregate_usage.py` (нет планировщика/cron).

**Причина.** Осознанный выбор итерации 28: горячий путь LLM не должен
ждать PostgreSQL, а Redis остаётся источником 429; durable-слой —
best-effort (как и `llm_calls`).

**Обход / текущее поведение.** `used = max(redis, usage_daily)` в
`/usage`, поэтому при наличии durable-строки показатель не «откатывается
вниз»; потеря возможна только для последней дельты при жёстком падении.
Скрипт можно запускать cron'ом (месячный отчёт + retention).

**План закрытия.** Outbox/очередь (Redis Stream/ARQ): сначала durable
INSERT, затем Redis-инкремент (или at-least-once ретраи); cron/Temporal
для `aggregate_usage.py` и алертов 80/100% (T-031b остаток).

**Прогресс (итерация 70, T-141).** Планировщик добавлен: `app/scheduler.py`
в compose-сервисе `scheduler` (03:15/03:45/1-е число 04:00, dry-run,
webhook-алерт, heartbeat). Upsert `usage_daily` идемпотентен по ключу и
накапливает дельты атомарно (тест на конкурентность — в
`test_usage_daily.py`). Остаётся lossless at-least-once: падение между
Redis-инкрементом и INSERT всё ещё теряет последнюю дельту — нужен outbox.

---

## KI-050 · Closed · Low · admin, api

**Симптом.** Экспорт `GET /v1/admin/exports/edits.jsonl` в схеме v2
строит пакет фактов на каждую правку (`load_analyses` + `build_fact_package`),
поэтому на десятках тысяч строк выгрузка будет заметно медленной (хотя
память не растёт — keyset-батчи). Cookie-сессия `admin_session`
разбирается функцией `decode_admin_session`, дублирующей internals
`SessionMiddleware` (риск при мажорном апдейте Starlette). Checksum/размер
и фоновая задача «>5 с» (из T-034) не реализованы.

**Причина.** DoD итерации 28 — рабочий UI-экспорт с фильтрами и защитой
ролей; большие выгрузки и подписанные ссылки — отдельный шаг.

**Решение (итерация 29, аудит).** После завершения генератора
`_iter_edits_jsonl` пишет в `audit_logs` запись
`action="dataset.export"`: актор (`jwt:<email>` / `session:<admin>`),
фильтры (`date_from`, `date_to`, `level`, `human_edited`,
`schema_version`), фактическое число строк (`rows`), флаг `completed`
(false — клиент оборвал стрим) и `trace_id` для корреляции с логами.
Аудит — best-effort в отдельной сессии:
сбой не ломает уже отданный ответ. Тесты:
`tests/integration/test_admin_exports.py` (4 теста аудита).

**Решение (итерация 31, фоновая выгрузка — закрыт).**
- Таблица `export_jobs` (миграция `b0c9d2f13425`): `status`
  (queued/running/done/failed), снимок `filters` JSONB, `actor`,
  `file_path`, `file_size`, `sha256`, `rows_exported`, `error`,
  `created_at/started_at/finished_at`.
- `POST /v1/admin/exports/jobs` (202) создаёт строку и ставит
  BackgroundTasks; `app/dataset/jobs.py` пишет NDJSON в `EXPORT_DIR`
  (`data/exports/`, вне web-root) батчами через `asyncio.to_thread`,
  атомарно переименовывает файл и заполняет checksum/размер.
- `GET /jobs`, `GET /jobs/{id}`, `GET /jobs/{id}/download` (409 — ещё
  не готово/failed, 410 — файл вне `EXPORT_DIR`); создание разрешено
  только admin/legacy, auditor читает и скачивает (RBAC).
- В админке — форма «Создать экспорт» (фильтры из формы), поллинг
  статуса и кнопка «Скачать»; аудит `dataset.export` теперь содержит
  `job_id` и `background=true`.
- Streaming-экспорт сохранён для небольших объёмов; общая выборка
  вынесена в `app/dataset/records.py`.

**Обход / текущее поведение.** v1-схема (`schema_version=1`) не требует
анализа и работает быстро; v2-выгрузку можно ограничить фильтрами
(date/level). Cookie-парсинг покрыт тестами (включая login-flow).

**Остаток.** Подписанные ссылки не входили в DoD (доступ по JWT/cookie);
джоба не переживает рестарт процесса — KI-053. Материализация пакетов
фактов v2 (`dataset_rows`) остаётся оптимизацией на будущее.

---

## KI-051 · Closed · Med · packaging, ci

**Симптом.** Production Docker-образ (`Dockerfile`, `docker-compose.prod.yml`)
не запускался: `uvicorn app.main:app` падал на импорте
`ModuleNotFoundError: No module named 'scripts'`. `app/api/v1/admin_exports.py`
импортировал `scripts.export_dataset`, но wheel собирается с
`packages = ["app"]` (`pyproject.toml`), а `Dockerfile` копирует только
`app` перед `pip install .`.

**Причина.** Антипаттерн «`app` → `scripts`»: CLI-скрипт использовался как
библиотека из API-слоя. Полный pytest этого не ловил, потому что в
репозитории `cwd` содержит `scripts/`; CI-job `docker` только собирал образ,
не проверяя импорт.

**Решение (итерация 28).** Переиспользуемые builder'ы
(`SCHEMA_VERSION`/`LEGACY_SCHEMA_VERSION`, `ExportStats`,
`build_fact_sheet`, `record_from_edit`, `load_system_prompt`) вынесены в
`app/dataset/export.py`; `scripts/export_dataset.py` реэкспортирует их
(публичный контракт CLI/тестов сохранён), API-слой импортирует только
`app.dataset.export`. В CI-job `docker` добавлен smoke-шаг
`docker run --rm chessannotator:ci python -c "import app.main"`.
Проверено эмуляцией wheel: копия только `app/` (без `scripts/`) →
`import app.main` успешен.


---

## KI-052 · Open · Low · db, observability

**Симптом.** `llm_calls` не партиционирована по месяцам: таблица остаётся
одним append-only отношением, а единственный механизм удержания —
батчевый `DELETE` в `scripts/prune_llm_calls.py` (KI-048).
При очень большом объёме `DELETE`-очистка создаёт мёртвые кортежи и
нагрузку на autovacuum; выборки «за месяц» не используют partition
pruning.

**Причина.** Осознанное решение итерации 29: Postgres native partitioning
требует, чтобы ключ партиционирования входил в каждый UNIQUE/PK-индекс.
Текущий `UNIQUE (trace_id, span_id)` пришлось бы заменить на
`(trace_id, span_id, created_at)`, а PK — на `(id, created_at)`; это
пересоздание таблицы, правка ORM-модели и тестов миграции. Для MVP
retention-скрипта достаточно, поэтому партиционирование вынесено
отдельно (в постановке итерации 29 оно было опциональным).

**Обход / текущее поведение.** Ежедневный `prune_llm_calls.py` держит
таблицу в пределах 90 дней; BRIN-индекс по `created_at` ускоряет
диапазонные чтения. Размер таблицы на dev/тестовых прогонах мал.

**План закрытия.** Отдельная миграция: новая партиционированная таблица
`llm_calls` (RANGE по `created_at`, помесячно), перенос данных, смена
уникального ключа на `(trace_id, span_id, created_at)`, автоматическое
создание партиций (pg_partman или cron-миграция на месяц вперёд),
адаптация `app.llm.calls` и тестов миграции.

---

## KI-053 · Closed · Low · admin, api

**Симптом.** Фоновая выгрузка `export_jobs` выполнялась через
`BackgroundTasks` в процессе API: при рестарте задача терялась, а строка
оставалась в `running`; API-процесс тратил event loop на тяжёлый JSONL.

**Решение (итерация 32).**
- `app/worker.py` + корневой `worker.py`: `arq`-воркер, задача
  `run_export_job(ctx, job_id)` вызывает `app.dataset.jobs.run_export_job`;
  `WorkerSettings` читает `ARQ_QUEUE_NAME` и `REDIS_URL`.
- `POST /v1/admin/exports/jobs` ставит задачу в arq
  (`enqueue_job`, `_job_id=export-job:<id>`); при недоступной очереди
  джоба помечается `failed`, клиент получает 503
  `export_queue_unavailable`.
- Recovery: `recover_stale_export_jobs` при старте API и воркера
  переводит `running` старше `EXPORT_JOB_STALE_MINUTES` (15) в `failed`;
  точка отсчёта — `started_at` (fallback `created_at`).
- Docker: сервис `worker` в `docker-compose.yml` и
  `docker-compose.prod.yml` (тот же образ, общий volume `data`/
  `prod_export_data`).
- Тесты: `tests/integration/test_export_jobs.py` — реальный arq Worker в
  burst-режиме, recovery, 503 при недоступной очереди.

**Остаток.** Retention `EXPORT_DIR`/`export_jobs` закрыт в итерации 33
(KI-054); подписанные ссылки — KI-057. `arq`-воркер не масштабирует
recovery по незавершённым задачам автоматически (только помечает stale
`running`).

---

## KI-054 · Closed · Low · admin, api

**Симптом.** Готовые JSONL и строки `export_jobs` не удалялись
автоматически; ссылка `GET /v1/admin/exports/jobs/{id}/download` не
подписана и требует JWT/cookie админки.

**Причина.** В DoD итераций 31–32 входили рабочая очередь и recovery, а
не жизненный цикл файлов/внешние ссылки.

**Решение (итерация 33).**
- `scripts/prune_export_jobs.py`: батчевый `DELETE` строк
  `created_at < cutoff` и удаление их файлов; удаляются только пути
  внутри `EXPORT_DIR` (`file_path` и канонический `edits-<id>.jsonl`),
  путь вне корня/симлинк пропускается с warning.
- Настройка `EXPORT_RETENTION_DAYS` (7); `--retention-days`,
  `--export-dir`, `--batch-size`, `--max-batches`, `--dry-run`, `--json`,
  exit codes 0/2. Файл удаляется до строки: падение оставляет строку без
  файла (410), а не файл-сироту.
- Инструкция по cron/systemd/Windows Task Scheduler —
  `GETTING_STARTED.md` §9.3.
- Тесты: `tests/unit/test_prune_export_jobs.py` (7) и
  `tests/integration/test_prune_export_jobs.py` (6) — старые
  строки/файлы, свежие остаются, батчи, `--max-batches`, dry-run,
  путь вне `EXPORT_DIR`, отсутствующий файл, CLI.

**Остаток.** Подписанные ссылки на скачивание (signed URL с TTL и
отдельным scope) — KI-057; доступ по-прежнему по JWT/cookie админки.

---

## KI-055 · Closed · Low · auth, security

**Симптом.** После итерации 32 закрыты email-верификация, сброс пароля и
глобальный logout, но frontend-страниц verify/reset не было: ссылка из
письма вела на JSON-эндпоинт, токен приходилось копировать в API вручную.

**Причина.** DoD итерации 32 — три backend-flow; UI и logout-all в меню
профиля остались на итерацию 33.

**Решение (итерация 33).**
- `/verify-email?token=…` — `GET /auth/verify-email` при монтировании,
  статусы «Идёт проверка…» / «Email успешно подтвержден!» / ошибка;
  после успеха профиль в `authStore` обновляется (если есть сессия).
- `/forgot-password` — форма email, нейтральное сообщение после 202
  (no enumeration); `/reset-password?token=…` — новый пароль + повтор,
  редирект на `/login` с сообщением об успехе.
- `AuthGate` при `is_verified=false` (роль `user`) показывает экран
  «Подтвердите email» с кнопкой повторной проверки профиля и выходом;
  admin/auditor — bypass, как на backend.
- Меню профиля в шапке: обычный выход и «Выйти со всех устройств»
  (`POST /auth/logout-all`, очистка store + редирект на `/login`).
- Ссылки в письмах теперь ведут на `APP_BASE_URL` (`/verify-email`,
  `/reset-password`), а не на API; `APP_BASE_URL` по умолчанию —
  `http://localhost:5173`.
- i18n RU/EN (≈40 ключей), Vitest `api.authFlow.test.ts` (7), Playwright
  `auth-flow.spec.ts` (9 сценариев × 2 проекта).

**Остаток.** Реальный SMTP/SES, 2FA/TOTP, SSO, per-(email, IP) лимит
попыток и resend-verification — KI-056. Access-токены по-прежнему живут
до 15 мин после logout-all (stateless JWT).

---

## KI-056 · Open · Low · auth, security

**Симптом.** Auth-flow работает, но письма не уходят по-настоящему:
`EMAIL_SENDER=mock` пишет ссылку в structlog/outbox. Нет 2FA/TOTP, SSO,
отдельного лимита попыток по (email, IP) и повторной отправки
verification-письма.

**Причина.** Каждый пункт требует внешнего провайдера/секретов или
нового объёма (TOTP-секрет, per-email счётчик, SSO-integration).
Итерация 33 закрывала frontend-UX, а не инфраструктуру доставки.

**Обход / текущее поведение.** В dev ссылка видна в логе
`email_mock_sent`; пароли — Argon2id; общий rate limit 10/мин на IP
защищает `/auth/*`; при потере письма пользователь может запросить
сброс пароля (но не resend verification).

**План закрытия.** SMTP/SES-реализация `EmailSender`; TOTP-секрет +
`/auth/2fa/*`; per-email счётчик попыток в Redis; endpoint
`POST /auth/resend-verification` с cooldown; SSO — T-118.

---

## KI-057 · Closed · Low · admin, api, security

**Симптом.** Готовый JSONL можно скачать только с JWT/cookie
админки (`GET /v1/admin/exports/jobs/{id}/download`); внешней ссылки с
коротким TTL для передачи файла нет.

**Причина.** Retention закрыт в итерации 33 (KI-054), а подписанные URL
требуют отдельного дизайна scope/подписи и не входили в DoD.

**Обход / текущее поведение.** Скачивание доступно роли admin/auditor;
файлы старше `EXPORT_RETENTION_DAYS` удаляются скриптом.

**План закрытия.** Подписанный URL (itsdangerous/JWT) с TTL и отдельным
scope `export:download`, выдача в `ExportJobResponse.download_url` без
Bearer; аудит скачивания сохранить.

**Закрыт в итерации 67 (T-139).** `app/signed_exports.py`: `itsdangerous`
с отдельной солью, `EXPORT_LINK_TTL_MIN=15`, scope `export:download`,
проверка ресурса и подмены. `_job_response` выдаёт подписанный `download_url`;
старый JWT/cookie-маршрут остался для совместимости. Интеграционный тест
`test_dataset_download_accepts_signed_url` скачивает JSONL без Bearer.

---

## KI-058 · Closed · Low · llm, web, docs

**Симптом (итерация 34).** Английская локализация (T-106) работала только
для комментариев: `app/prompts/*_en.txt` и `language`/`Accept-Language` в
`/v1/commentary`; чат (`/v1/chat`), PDF-подписи, ошибки API и часть
интерфейсных сообщений оставались русскими. Английские промпты лежали
файлами и не редактировались через админку (`prompts` хранил только ru).

**Причина.** DoD итерации 34 — комментарии; полная локализация продукта
требовала отдельного прохода по чату, PDF, ошибкам и prompt registry.

**Обход / текущее поведение (v1.0.0, итерация 35).** Локализация расширена
(единое разрешение языка: поле `language` → `Accept-Language` →
`DEFAULT_LANGUAGE`):

- `/v1/chat` и `/v1/chat/stream` принимают `language`; английский
  системный промпт — `app/prompts/chat_en.txt`;
- PDF-экспорт `GET /v1/commentaries/{id}/export/pdf` принимает
  query-параметр `language`; при `en` — английские заголовки и подписи
  (содержимое PGN/SAN не зависит от языка);
- `detail` доменных ошибок API локализуется по `Accept-Language`
  (`code` и HTTP-статус не меняются);
- интерфейс — RU/EN (`react-i18next`), включая плейсхолдер `/history`
  для неподтверждённых.

**Остатки (зафиксированы внутри закрытой записи; отдельные KI не
заводятся).**

- (a) **Факт-пакет остаётся русским:** оценки, мотивы, метаданные и
  SAN-варианты формируются на ru; LLM переводит/пересказывает их на
  выбранном языке. Для EN-текста возможны кальки терминов.
- (b) **Английские промпты — файлы:** `*_en.txt` и `chat_en.txt` не
  редактируются в админке и не хранятся в таблице `prompts` (нет колонки
  `language` и версий en-промптов).
- (c) **Нет вычитки носителем:** английские промпты и сгенерированные
  тексты не проходили стилистическое ревью native speaker'ом.

**План закрытия остатков (бэклог).** Миграция `prompts.language` +
редактирование en-промптов в админке; `commentaries.language` для
аналитики/экспорта; вычитка en-промптов носителем. Открытые ограничения
локализации в реестр не возвращаются — KI-058 закрыт в объёме v1.0.0.

---

## KI-059 · Open · Low · billing, stripe

**Симптом.** Billing-флоу (T-083/T-084) не проверен против живого Stripe:
в этой среде нет `STRIPE_SECRET_KEY`/`STRIPE_WEBHOOK_SECRET`/`STRIPE_PRICE_ID`
и тестового аккаунта Stripe. Реальный Checkout/Payment Element и доставка
webhook из Stripe Dashboard не запускались.

**Причина.** Внешний провайдер и секреты, как у SMTP (KI-056): без них
нельзя создать Customer, Checkout Session и Portal Session.

**Обход / текущее поведение.** Контракт покрыт:

* unit-тестами `tests/unit/test_billing_gateway.py` — аргументы
  `stripe.Customer/Checkout/Portal`, поиск/создание Customer, ошибки SDK,
  проверка подписи `stripe.Webhook.construct_event` (HMAC-SHA256);
* integration `tests/integration/test_billing.py` — реальный PostgreSQL,
  подписанные mock-события `checkout.session.completed` и
  `customer.subscription.deleted` меняют `users.tier`, идемпотентность,
  400/503 на подпись/конфиг, 409 на повторный checkout/отсутствие Customer;
* E2E `billing.spec.ts` — кнопки, редирект на Checkout, success/cancel,
  Customer Portal в mocked-режиме.

Без ключей checkout/portal/webhook отвечают `503 billing_not_configured`,
остальное приложение работает. С ключами в `.env` эндпоинты готовы к
живому прогону.

**План закрытия.** Создать тестовый Stripe-аккаунт, задать ключи и цену,
зарегистрировать webhook на `/v1/billing/webhook`, пройти Checkout
тестовой картой `4242…`, проверить `tier='pro'` и Customer Portal; отменить
подписку и проверить возврат в `free`. Результат — в отчёте следующей
billing-итерации.

---

## KI-060 · Open (частично исправлен) · Med · llm, training, dataset

**Симптом.** LoRA-адаптер `qwen-7b-tokenizer` (Qwen2.5-7B) в комментарии
на русском языке выдаёт **смешанный китайский текст**: судья LLM-as-judge
зафиксировал китайские слова/иероглифы в одном из 5 комментариев
(итерация 48). Средняя оценка 7B — **3.33/10** против **4.40/10** у
zero-shot Qwen3-4B; помимо дрейфа языка судья отмечает выдуманные лучшие
ходы и путаницу сторон. Отчёт — `docs/development/reports/LLM_EVAL.md`,
сырые оценки — `llm_eval_results.json` (модель `qwen-7b-tokenizer`; на
момент итерации 48 — файл перезаписан прогонами v2/v3).

**Причина.** Переобучение на узком и шумном golden-датасете: ~1000
примеров, сгенерированных той же 4B-моделью, 3 эпохи QLoRA. Базовая
Qwen2.5-7B мультиязычна и «китаецентрична»; при малом объёме
русскоязычных SFT-пар и высокой LR распределение языка сдвигается к
китайскому. Промпт требует русский текст, но валидатор проверяет только
легальность SAN, а не язык/алфавит, поэтому дрейф не отсекается.

**Обход / текущее поведение.** 7B-адаптер в продакшене **не
используется**: остаётся базовая 4B (Qwen3-4B). 3B-адаптер также
отклонён (KI-030, 2.87/10). Промпты очищены от few-shot триггеров
(итерация 48), но это не лечит языковой дрейф.

**Что сделано в итерации 49 (частичное исправление).**
1. В `app/commentary/semantic.py` добавлен CJK-детектор: `has_cjk`,
   `count_cjk`, `cjk_share`, `strip_cjk_sentences`, `sanitize_cjk`,
   `cjk_warning`. Диапазон — CJK Unified Ideographs (U+4E00–U+9FFF);
   порог «слишком много» — `CJK_MAX_SHARE = 0.10` от непустых символов.
2. `app/commentary/service.py` (`_generate_with_validation`) при
   иероглифах делает **один** retry с подсказкой «Отвечай только на
   русском языке. Убери китайские иероглифы». Если иероглифы остались,
   предложения с ними вырезаются; при доле выше порога или пустом
   остатке — `LLMValidationError` (502), а в лог пишутся
   `commentary_cjk_detected`/`commentary_cjk_stripped`/
   `commentary_cjk_dropped` (только счётчики, без текста LLM).
3. `scripts/build_gold_dataset_v2.py` генерирует обучающий набор сильной
   моделью DeepSeek (`deepseek-chat`) в двух режимах: PGN и
   `--positions data-chess/positions.jsonl` (упрощённый пакет — только
   текущая позиция и оценка, без истории ходов). Оба режима используют
   ту же SAN/CJK-политику; `--dry-run` проверяет пайплайн без API.
4. Тесты: `tests/unit/test_cjk_detector.py` (включая граничные кодовые
   точки), `tests/unit/test_commentary_cjk.py` (retry/вырезание/отказ),
   `tests/unit/test_build_gold_dataset_v2.py` (MockTransport DeepSeek,
   PGN и positions).

**Остаток (обновлено в итерации 57).**
* **SSE комментария** (`app/commentary/streaming.py`) с итерации 53
  фильтруется: `CjkStreamBuffer` не пропускает иероглифы в `delta`,
  буфер ограничен, legacy cache-hit очищается.
* **SSE чата** (`app/chat/streaming.py`) с итерации 57 фильтруется так же:
  `CjkStreamBuffer` вынесен в общий `app/streaming.py`, чанки LLM проходят
  через буфер — иероглифы не попадают в `delta`; legacy cache-hit очищается
  `sanitize_cjk` (отклонённый или пустой после очистки ответ генерируется
  заново); ответ только из иероглифов → `error` `llm_empty` без записи; в
  лог — только счётчики (`chat_cjk_stream_stripped`,
  `chat_cache_cjk_dropped`). Тесты: 4 integration в
  `tests/integration/test_streaming.py`. Стриминговый остаток KI-060 закрыт.
* **Диапазон детектора** — только CJK Unified Ideographs (U+4E00–U+9FFF):
  кана, хангыль, Ext-A/B, compatibility ideographs и fullwidth-формы не
  вырезаются (осознанное ограничение, а не регрессия).
* **В стриме нет retry:** в отличие от `_generate_with_validation`
  (сервис переспрашивает и при доле CJK выше `CJK_MAX_SHARE` отклоняет),
  стрим только вырезает предложения с иероглифами — текст уже показан
  клиенту, переспрашивать поздно. Доля CJK в стриме не отклоняется, а
  очищается; ответ, целиком состоящий из иероглифов, даёт `llm_empty`.
* **SAN-валидация** идёт по **очищенному** тексту (тому, что видел
  клиент): нелегальный ход, спрятанный в вырезанном CJK-предложении, в
  стрим не попадает и не валидируется. Это осознанное расхождение с
  сервисом, который проверяет исходный ответ до вырезания.
* **TTFT:** первый `delta` приходит позже — буфер ждёт конца предложения
  или 20–30 символов; уменьшать шаг нельзя без роста риска утечки
  CJK-предложения.
* **Eval-метрика** (`evaluate_llm.py`, с итерации 50) только измеряет
  CJK-долю; обучение v4 (500+ PGN) остаётся главным способом устранить
  причину.

Полное закрытие по-прежнему требует переобучения 7B на PGN-датасете
(v3/v4): сам детектор отсекает дрейф в ответе, но не устраняет его
причину.

**Итерация 66 (v4-7B на RTX 3060 12 GB).** Обучение (QLoRA 4-bit, 556
записей v4, loss 1.849) и GGUF-экспорт выполнены на удалённом узле; eval
на 5 партиях (`club`, тот же замороженный набор и судья, что и у baseline):
средняя **3.20/10** — факт 3.00, польза 3.00, стиль 3.60; baseline v3
**3.60/10** (Δ **−0.40**), объяснения 40% (2/5). **CJK 0.00%, 0/5
комментариев** достигнуты после пост-фильтра: в логе eval один ответ дал
`commentary_cjk_stripped` (56 иероглифов, вырезано 2 предложения), то есть
модель всё ещё генерирует дрейф. Порог **7/10** и ориентир **4.40/10** не
взяты, поэтому KI-060 остаётся **Open**, T-104b — in progress. LM Link на
узле Offline (`tsnet_up_failed`, политика Windows/Tailscale), eval шёл через
отдельный llama-server. Отчёты: `LLM_EVAL_V4_7B.md`,
`LLM_EVAL_V3_VS_V4_7B.md`, `v1.2.0/ITERATION-66-INFRA.md`.

**Прогресс в итерации 52 (v3-PGN).** Адаптер `qwen-7b-tokenizer_gguf-v3`
обучен на **50 PGN-партиях** DeepSeek (`data/gold_dataset_v2_games.jsonl`,
PGN-режим `build_gold_dataset_v2.py`). Eval: средняя **3.67/10**,
объяснения **67% (2/3)**, **CJK 0.00% (0/3)** — впервые полностью чистый
прогон 7B без иероглифов. Статус остаётся **Open**, потому что:
(а) выборка мала — оценён 1 комментарий из 5 (2 ошибки Stockfish, 2 —
судья без JSON); (б) 50 записей не устраняют причину дрейфа — нужен v4 на
**500+ PGN-записей** (`GPU_TRAINING_GUIDE.md` §6.2); (в) SSE-комментария
фильтруется с итерации 53, но chat-SSE и диапазон U+4E00–9FFF остаются.

**Что сделано в итерации 53 (SSE-фильтр комментария).**
1. В `app/commentary/streaming.py` добавлен `CjkStreamBuffer`:
   чанки копятся до конца предложения (латинские терминаторы — только
   перед пробелом/концом, CJK `。！？` — всегда) или до 20–30 символов по
   границе слова; каждый кусок перед `delta` проверяется на CJK.
2. Предложения с иероглифами вырезаются
   (`strip_cjk_sentences`), при пустом остатке кусок отбрасывается;
   иероглифы не попадают ни в один `delta`. Буфер ограничен
   `MAX_DELTA_CHARS`, поэтому длинный CJK-ран без пунктуации не утекает и
   не копится бесконечно.
3. Клиенту и в `commentaries.text` уходит **очищенный** текст
   (`text == "".join(deltas).strip()`); `done` — только после SAN-проверки
   очищенного текста.
4. Legacy cache-hit очищается `sanitize_cjk`: частичный дрейф вырезается,
   почти целиком CJK-ответ (доля > `CJK_MAX_SHARE`) считается непригодным
   и генерируется заново; в лог — только счётчики
   (`commentary_cjk_stream_stripped`, `commentary_cache_cjk_dropped`).
5. CJK-only ответ без вырезанных предложений → `llm_empty` с detail
   «только китайские иероглифы — ответ отфильтрован», запись не
   создаётся.
6. Тесты: `tests/unit/test_streaming_cjk.py` (16 unit-тестов буфера:
   границы предложений, посимвольная подача, граница чанка, длинный
   CJK-ран, `。` без пробела, `\r\n`, Unicode вне диапазона, flush,
   параметры) и `tests/integration/test_streaming.py` (мок-LLM + SSE:
   очищенные delta, persist очищенного текста, CJK-only error, грязный и
   отклонённый cache-hit).

**План закрытия.**
1. ~~Пересобрать golden dataset более сильной моделью (DeepSeek) —
   меньше шума и галлюцинаций (T-104b).~~ Инструмент готов в итерации 49
   (`scripts/build_gold_dataset_v2.py`); реальная генерация — следующий шаг.
2. ~~Добавить проверку языка в eval/валидатор: доля CJK-символов,
   отсутствие иероглифов, доля кириллицы; при дрейфе — retry/отбраковка.~~
   Сделано в итерации 49 для сервиса и генератора датасета, в итерации 50 —
   CJK-метрика в `scripts/evaluate_llm.py` (консоль, `LLM_EVAL.md`, JSON).
3. Масштабировать датасет до **500+ PGN-записей** (v4; PGN-режим
   `build_gold_dataset_v2.py`, ориентир 1000–2000 — `GPU_TRAINING_GUIDE.md`
   §6.2) и переобучить 7B с `--lr 1e-4 --epochs 1`; оценить на 30–50
   партиях. Версия v3 на 50 записях дала **3.67/10** (+1.00 к v2-FEN), но
   всё ещё ниже baseline 4B (4.40/10).
4. Закрыть KI-060, когда 7B даёт 5/5 комментариев без CJK и не ниже
   baseline 4B (4.40/10), **и CJK-фильтр добавлен в chat-SSE**
   (`app/chat/streaming.py`); диапазон U+4E00–9FFF и TTFT остаются
   задокументированными ограничениями.

**Решение Владельца (2026-11-29).** Сначала **добучение** v4-7B на
500+ PGN-записях с замороженным eval-набором 30–50 партий; пересмотр порога
7/10 в `SPEC.md` — только **после** повторного eval. До тех пор KI-060
остаётся Open, T-104b — `[~]`; снижать порог «под результат» запрещено.

---

## KI-061 · Closed · Med · llm, dataset, training

**Симптом.** LoRA-адаптер 7B **v2-FEN** (`qwen-7b-tokenizer_gguf-v2`),
обученный на датасете `build_gold_dataset_v2.py --positions` (упрощённый
пакет: только FEN, сторона хода, оценка и лучший ход), на инференсе
получает **полный PGN-пакет фактов** (`build_fact_package`: история ходов,
ключевые моменты, рекомендация). Судья фиксировал системные галлюцинации:
выдуманные лучшие ходы, путаницу сторон, неверные дебюты и оценки; средняя
— **2.67/10**, худшая из всех LoRA-прогонов (v1 — 3.33, baseline 4B —
4.40).

**Причина.** Format mismatch: формат обучающих пар «пакет фактов →
комментарий» не совпадал с форматом инференса. Модель на коротком
FEN-пакете не видела истории партии и училась «додумывать» контекст вместо
того, чтобы опираться на факты; на инференсе эти выдумки попадали в
комментарий.

**Обход / текущее поведение.** В v3 датасет собран **PGN-режимом**
(`scripts/build_gold_dataset_v2.py`, 50 партий от DeepSeek,
`data/gold_dataset_v2_games.jsonl`) — тот же полный пакет фактов, что
строит сервис на инференсе. Eval итерации 52: **3.67/10**, объяснения
**67% (2/3)**, CJK **0.00% (0/3)**, рост **+1.00** к v2-FEN; судья больше
не находит грубых выдуманных ходов, остаточные замечания — название дебюта
и одна неверная альтернатива. FEN-режим оставлен только как
диагностический (`GPU_TRAINING_GUIDE.md` §6.2).

**Закрыт в итерации 52.** Формат обучения выровнен с форматом инференса;
источник данных — PGN-режим DeepSeek; подтверждение — `LLM_EVAL.md`
(сравнительная таблица v1/v2-FEN/v3/baseline) и
`llm_eval_results.json`. Остаточные проблемы качества — KI-023
(атрибуция оценок/мотивов) и KI-060 (объём данных и CJK); новых KI запись
не требует.

**План закрытия.** Не требуется — закрыт. Контроль регрессии: v4-датасет
(500+ PGN) должен собираться только PGN-режимом; при возврате FEN-режима в
обучение KI-061 переоткрыть.

> Запись восстановлена в реестре в итерации 52: KI-061 фигурировал в
> постановке, но отсутствовал в `KNOWN_ISSUES.md`; зарегистрирован сразу
> со статусом **Closed** по результатам v3-PGN.
>
> Артефакты v2-обучения (датасет, логи, отчёт итерации) в git не сохранены:
> записи об итерации 51 в `RELEASES.md` нет, поэтому связка
> «v2-FEN ↔ `--positions`» зафиксирована постановкой итерации 52; в
> репозитории подтверждены только имя модели
> `qwen-7b-tokenizer_gguf-v2` и оценка **2.67/10** (коммит `4197448`).

---

## KI-062 · Closed · Critical · api, docs, compliance

**Симптом.** `SPEC.md:299-300,345-349` описывает `DELETE /v1/users/me` и
`GET /v1/users/me/export` как работающие GDPR-эндпоинты; в коде
`app/api/v1/users.py:74` — только `GET /users/me/usage`. Интеграционных тестов нет.
**Причина.** T-139 («GDPR-эндпоинты и подписанные URL экспортов») остаётся `[ ]`;
SPEC был обновлён вперёд реализации. Нарушение RULES §5.1 «источник истины — один».
**Обход / текущее поведение.** Пользователь не может удалить аккаунт или запросить
экспорт через API; доступны только административные выгрузки `export_jobs`.
**План закрытия.** Итерация 67, T-139: оба эндпоинта с изоляцией по владельцу,
аудит удаления, подписанная ссылка с коротким TTL и отдельным scope. KI-057 закрывается
вместе. Отчёт — `reports/v1.5.0/ITERATION-67.md`.

**Закрыт в итерации 67 (T-139).** `DELETE /v1/users/me` удаляет все связанные
строки явно (FK `SET NULL` обходится) и пишет `user.delete` в аудит в той же
транзакции; `GET /v1/users/me/export` выдаёт ZIP + подписанную ссылку;
`GET /users/me/export/download` качает архив без JWT. 10 новых тестов
(5 unit + 5 integration), полная сюита — 1497 passed. SPEC §5 теперь
соответствует коду.

---

## KI-063 · Closed · High · llm, security

**Симптом.** Единого `SafeHttpClient` нет: `app/llm/openai_client.py` и
`app/rag/embedder.py` создавали `httpx.AsyncClient` напрямую с URL из ENV.
**Причина.** RULES §7.4 требует проверки всех DNS-адресов, защиты от DNS rebinding и
ручной перепроверки редиректов; `DESIGN_ADMIN_AND_OPS.md:1138` заявляет allowlist
провайдеров, но в коде его нет.
**Закрыт в итерации 71.** Добавлен `app/security/safe_http.py`:
`SafeAsyncHTTPTransport` резолвит все A/AAAA, запрещает непубличные адреса и
подключается к уже проверенному IP (DNS pinning), сохраняя исходные `Host` и SNI
(сертификат TLS проверяется для настоящего имени). Локальные бэкенды разрешаются
только через `OUTBOUND_ALLOWED_HOSTS` (по умолчанию loopback + docker-host).
LLM и embeddings используют `create_safe_async_client` с `trust_env=False`, чтобы
прокси из окружения не обошёл проверку. Тесты — `tests/unit/test_safe_http.py`.
**Остаток.** `httpx` по умолчанию не следует редиректам; если их включат,
каждый редирект проходит тот же транспорт и проверяется заново.

---

## KI-064 · Closed · High · api, audit, finops

**Симптом.** `app/audit.py` и `app/api/ratelimit.py` брали первый
`X-Forwarded-For` и `X-User-Id` безусловно; `app/finops.py` делает это только
при `TRUST_FORWARDED_FOR=true`.
**Причина.** Непоследовательная доверительная модель: клиент может подменить XFF и
обойти rate limit, а `X-User-Id` — записать в аудит чужой actor (hash-chain при этом
остаётся целой).
**Закрыт в итерации 71.** `RateLimitMiddleware` и `audit.client_ip` учитывают XFF
только при `TRUST_FORWARDED_FOR=true`; prod-compose/настройки передают флаг в
middleware. `X-User-Id` больше не читается: `get_current_user` кладёт проверенного
пользователя в `request.state.user`, и аудит берёт `jwt:<id>` (admin — из
`request.state.admin_user`), иначе `anonymous:<ip>`. Тесты —
`tests/unit/test_request_identity.py`, `test_rate_limit.py`.
**Остаток.** Для корректного IP за прокси оператор обязан явно включить
`TRUST_FORWARDED_FOR` и ограничить доступ к приложению доверенным прокси.

---

## KI-065 · Closed · High · auth, deploy

**Симптом.** `AUTH_COOKIE_SECURE=false` (`app/config.py`) и не переопределён в
`docker-compose.prod.yml`; `POSTGRES_PASSWORD` имел dev-дефолт `chess_dev_password`.
**Причина.** Нет fail-fast на dev-дефолты в проде; refresh-cookie может уйти без `Secure`.
**Закрыт в итерации 71.** `_validate_security_defaults` для `APP_ENV=prod` требует
`AUTH_COOKIE_SECURE=true` и `POSTGRES_PASSWORD` длиной ≥ 16 символов, отличный от
dev-плейсхолдеров. Prod-compose задаёт `AUTH_COOKIE_SECURE: "true"` для app/worker/
scheduler и требует пароль через `${POSTGRES_PASSWORD:?…}` (без дефолта). Тесты —
`tests/unit/test_config_security.py`.
**Остаток.** `OTEL_ENABLED` намеренно не форсируется: observability-стек опционален
и не является security-контролем; эксплуатационный чек-лист — в README.

---

## KI-066 · Closed · High · api, deploy

**Симптом.** `app/api/v1/health.py:67-83` всегда возвращает HTTP 200, даже когда
компоненты `degraded`/`error`; `/live` и `/ready` отсутствуют.
**Причина.** Один совмещённый healthcheck не различает «процесс жив» и «зависимости
готовы»; Docker healthcheck (`prod.yml:42-47`) не может отметить контейнер нездоровым.
**Обход / текущее поведение.** Статус виден только в теле ответа; оркестратор на него
не реагирует.
**План закрытия.** `/live` (процесс) и `/ready` (БД/Redis/Stockfish) с корректными
кодами; пробы в compose/k8s; отдельный readiness для LLM-провайдера.

**Закрыт в итерации 68.** `/v1/live` (всегда 200) и `/v1/ready` (200/503,
компоненты `db/redis/stockfish`; LLM опциональна); prod healthcheck
(`docker-compose.prod.yml`) переключён на `/v1/ready`. `/v1/health` сохранён
для обратной совместимости (200 + статус в теле).

---

## KI-067 · Closed · High · api

**Симптом.** Единый формат `{"detail","code"}` работает только для `AppError` и 500.
422 FastAPI возвращает массив `loc/msg/type`, `/v1/ingest:49,56` — голый `HTTPException`
без `code`.
**Причина.** Нет `RequestValidationError`-хендлера и RFC 9457 `problem+json`.
**Обход / текущее поведение.** Клиент (`web/src/api.ts`) разбирает ошибки
по двум форматам вручную.
**План закрытия.** Один error-handler для всех кодов, машиночитаемый `code`, эхо
`X-Request-Id`; обновить контракт в SPEC и тесты API.

**Закрыт в итерации 68.** `RequestValidationError` (422 → `validation_error`)
и `StarletteHTTPException` (404/405/… → `not_found`/…) отдают
`{"detail","code"}`; `X-Request-Id` возвращается в заголовке; `/v1/ingest`
переведён на доменные ошибки; SPA 404 тоже JSON. RFC 9457 сознательно не
внедрён: смена `Content-Type` сломала бы существующих клиентов.

---

## KI-068 · Closed · High · api, billing

**Симптом.** Повтор `POST /v1/analyze` (`analyze.py:120-169`), `/commentary`
(`commentary.py:135-194`), `/chat` (`chat.py:144-188`) создаёт новые записи и новый
платный учёт. Дедуп есть только у export jobs (`admin_exports.py:333-336`).
**Причина.** Нет `Idempotency-Key`, таблицы дедупликации и UUID-ключа запроса (связано с KI-016).
**Обход / текущее поведение.** Клиент сам должен избегать повторов.
**План закрытия.** Idempotency-ключ с TTL в Redis/БД для мутаций; в response — тот же
результат при повторе; интеграционные тесты.

**Закрыт в итерации 68.** `app/api/idempotency.py`: `SET NX EX` (lock 60 с,
результат 24 ч), ключ = `sha256(Idempotency-Key)` + subject из `request_subject`
(JWT/IP) + путь; replay до TokenBudget (нет двойного списания), заголовок
`Idempotent-Replayed: true`; SSE-маршруты исключены; Redis fail-open.

---

## KI-069 · Closed · High · observability

**Симптом.** `structlog.configure(...)` в `app/` отсутствует: работает дефолтный
цветной `ConsoleRenderer`. `Settings.log_level` (`config.py:16`) нигде не применяется.
**Причина.** Требование RULES §3.1 «structured JSON» не выполнено.
**Обход / текущее поведение.** Логи не разбираются как JSON в Grafana/Loki.
**План закрытия.** Настроить `JSONRenderer` + `ProcessorFormatter`, уровни из
`Settings.log_level`, тест формата логов.

**Закрыт в итерации 68.** `app/logging_config.py`: `structlog.configure` +
`ProcessorFormatter(JSONRenderer)` на stdlib-root, уровень из `Settings`,
`trace_id/span_id` из contextvars; конфигурация идемпотентна при повторных
`create_app()`. Тест `test_logging_config.py` проверяет JSON и поля уровня.

---

## KI-070 · Closed · High · ci

**Симптом.** `pytest-cov` в `pyproject.toml:74`, но `--cov` нет в `addopts` и в
`ci.yml:74-82`; цель ≥80% для `app/` (RULES §4.4) не измеряется.
**Причина.** Нет coverage gate в CI.
**Обход / текущее поведение.** Покрытие оценивается вручную.
**План закрытия.** `pytest --cov=app --cov-report=xml --cov-fail-under=80` + артефакт
отчёта; отдельный порог для `web/src` (≥60%).

**Закрыт в итерации 68.** CI-шаг `Pytest` запускается с `--cov=app
--cov-report=term-missing --cov-report=xml --cov-fail-under=80`;
`coverage.xml` загружается артефактом и добавлен в `.gitignore`.
Фактическое покрытие на этой итерации — **90%** (7809 строк, 743 непокрытых).
Порог для `web/src` остаётся задачей KI-074.

---

## KI-071 · Closed · High · web

**Симптом.** `app.ts:174` — `JSON.parse(text) as T`; SSE-пейлоады `as unknown as`
(`:619,626`); Zod отсутствует в `web/package.json`.
**Причина.** Нет runtime-валидации на границе API, обещанной RULES §3.2 («когда
появится Zod — T-019+»). T-019 закрыт без неё.
**Обход / текущее поведение.** Дрейф контракта приводит к падению рендера.
**План закрытия.** Zod-схемы для всех response и SSE-событий, тесты на невалидный ответ.

**Закрыт в итерации 69.** `web/src/schemas.ts` (Zod 4, `z.looseObject`), `requestJson`/
`requestVoid` в `api.ts`, валидация `meta/delta/done/error` в SSE, `performRefresh`
через схему. Битый JSON/схема → `ApiError code=invalid_response` (не `SyntaxError`);
лишние поля бэкенда сохраняются. Тесты: `schemas.test.ts` (7), `api.validation.test.ts` (5).

---

## KI-072 · Closed · High · web, a11y

**Симптом.** Ходы (`MoveList.tsx:47-67`), граф (`EvalGraph.tsx:55-111`) и доска
(`Board.tsx:54-60`) доступны только мышью; `tabIndex`/`onKeyDown` — по одному
вхождению; модалка (`UsageBadge.tsx:112-172`) без Escape/focus trap; меню
(`ProfileMenu.tsx:37-115`) без стрелочной навигации.
**Причина.** Не соблюдены WCAG 2.1.1/2.1.2 и WAI-ARIA Dialog/Menu patterns.
**Обход / текущее поведение.** ARIA-разметка частично есть (56 атрибутов).
**План закрытия.** Клавиатурная навигация по доске/ходам, skip-link, focus trap и
возврат фокуса, axe-тесты в Playwright.

**Закрыт в итерации 69.** `MoveList` — roving tabindex + Arrow/Home/End; `EvalGraph` —
`role="slider"` и те же клавиши; `AnalysisWorkspace` — глобальные клавиши (игнорируют
input/textarea/select), focusable-обёртка доски и sr-only live-регион; `UsageBadge` —
Escape, focus trap, начальный фокус на «Закрыть» и возврат; `ProfileMenu` — стрелки/
Home/End/Escape; `Layout` — skip-link, `#main-content`, синхронизация `lang`; CSS —
focus-ring, `.sr-only`, `prefers-reduced-motion`. Тесты: MoveList (2), UsageBadge (2),
ProfileMenu (2). Axe-тесты остаются улучшением KI-074.

---

## KI-073 · Closed · High · web

**Симптом.** `api.ts:58-83,544-574` не используют `AbortSignal.timeout`; повтор —
только после 401; обрыв SSE не переподписывается. Компонентных тестов нет: все 13
Vitest-файлов — `.test.ts`, jsdom не настроен (`vite.config.ts:79-83`).
**Причина.** Нет защиты от висячих запросов/transient-ошибок и тестов состояний UI.
**Обход / текущее поведение.** AbortController используется только для SSE при unmount.
**План закрытия.** Таймауты, ограниченный retry с backoff, jsdom + тесты
loading/error/stop/ARIA компонентов.

**Закрыт в итерации 69.** JSON-таймаут 20 с, refresh 10 с, SSE connect 15 с и
idle 60 с (`reader.cancel`); retry с экспоненциальным backoff только для GET/429/5xx
(POST не повторяется без явной опции); `ChatPanel` откатывает оптимистичное
сообщение при ошибке, `role="alert"` и sr-only live-статус. jsdom + Testing Library
(`src/test/setup.ts`), 6 компонентных тестов, `test:coverage` (baseline 43%;
цель 60 — KI-074). Тесты: `api.retry.test.ts` (4), `api.validation.test.ts` (5).

---

## KI-074 · Closed · Med · docs

**Симптом.** README:422-423 — v1.2.0/итерация 65 (факт — итерация 66), README:455 —
25 Open/36 Closed (факт — см. сводку), PROMPT_CURRENT:3 — итерация 24,
ARCHITECTURE:1 — v1.0.0, USER_GUIDE:1 — v0.1.0, CHANGELOG — без `[1.3.0]…[1.5.0]`.
Строка истории в сводке KNOWN_ISSUES повреждена вставкой текста про KI-034.
**Причина.** RULES §5.1/§6.3 (синхронизация документов после каждой итерации) не
соблюдается; метрики дублируются в нескольких файлах.
**Обход / текущее поведение.** Источником истины фактически служат RELEASES.md и TODO.md.
**План закрытия.** Одна итерация на синхронизацию: ссылки вместо копий метрик,
актуальные версии/счётчики, исправление строки истории; CHECK в CI на присутствие
секции текущей версии в CHANGELOG.

**Закрыт в итерации 70.** `PROMPT_CURRENT` (v2.3, итерация 69), `ARCHITECTURE`
(v1.5.0, `/live`/`/ready`, GDPR), `USER_GUIDE` (v1.5.0 + раздел клавиатуры),
README-счётчики актуализированы. Coverage `web/src` поднят с 43% до **71.74%**
(13 новых тестовых файлов, 97 тестов; порог в `vite.config.ts` — 60%). Добавлен
`web/e2e/a11y.spec.ts` (axe, `color-contrast` и `.board-wrap` исключены — KI-075).
`X-Request-Id` эхо-возвращается на всех ответах, включая 429 от middleware
(`TraceMiddleware`), с тестом. CHECK секции CHANGELOG добавляется при выпуске
релиза (тег `v1.5.0`).

---

## KI-075 · Closed · Med · web, a11y

**Симптом.** `react-chessboard` 5.12.1 рендерил каждую фигуру как
`<div role="button" tabindex="0" aria-roledescription="draggable">` без
`aria-label`/`aria-labelledby`; axe-правило `aria-command-name` давало десятки
нарушений.
**Причина.** Внутренний DOM библиотеки; наш код оборачивал доску в
`role="group"` с `aria-label` (KI-072), но не контролировал клетки/фигуры.
**Закрыт в итерации 72.** Проверены версии `react-chessboard` до 5.12.4 —
`aria-label` для фигур так и нет. Доска переведена на собственный рендер
(`web/src/components/Board.tsx`): у каждой клетки есть `aria-label`
с координатой и фигурой (`e4 — белая пешка`), в просмотровом режиме клетки
неинтерактивны, в режиме разбора это кнопки с pointer-drag и клавиатурным
ходом (Enter/Space, выбор клетки → целевая клетка). DOM-контракт e2e сохранён:
`[data-square]`, `[data-piece]`, `<svg viewBox="0 0 2048 2048">` со стрелками.
`.exclude(".board-wrap")` убран из `web/e2e/a11y.spec.ts`; сканы для главной и
разбора проходят без нарушений (chromium и mobile). E2E-хелпер
`dragSquare` теперь прокручивает доску один раз до измерений — прежний вызов
`scrollIntoViewIfNeeded` между замерами сдвигал доску.
**Остаток.** `react-chessboard` остаётся зависимостью только ради
`defaultPieces` (SVG-фигуры); при желании их можно вынести в локальные ассеты.

---

## KI-076 · Open · High · deploy, infra

**Симптом.** T-123 (reverse SSH GPU tunnel + деплой на VPS) не выполнен:
нет облачного хоста, SSH-доступа и ключей Selectel в текущей среде.
Код (`BackendRouter`, `LLM_LOCAL_BACKEND_URL`, circuit-breaker) и гайд
`DEPLOYMENT_GPU_TUNNEL.md` готовы; отсутствует только практический деплой
и живая проверка туннеля.
**Причина.** Внешняя инфраструктура/секреты вне репозитория; RULES §9 —
это блокер, а не повод «сделать вид».
**Обход / текущее поведение.** Локальный/облачный запуск возможен с
`LLM_LOCAL_BACKEND_URL` (LM Studio/LM Link) и fallback на DeepSeek; VPS
не развёрнут, `v1.5.0` выпускается без живого облачного деплоя.
**План закрытия.** Владелец предоставляет VPS (Selectel) + SSH-ключ;
выполнить шаги `DEPLOYMENT_GPU_TUNNEL.md`: reverse-туннель, `VLLM_BASE_URL`
на адрес туннеля, `GET /v1/ready` и smoke на облачном стенде, зафиксировать
в отчёте. До этого T-123 — `[~]`.

---

## KI-077 · Closed · Low · tests

**Симптом.** После локального real-backend E2E (`e2e-*@example.com`)
`test_admin_exports.py::test_export_v2_streams_fact_sheet_dataset` и
`test_export_jobs.py::test_create_job_runs_and_downloads` падали:
`rows_exported == 2` вместо 1, потому что в общей dev-БД осталась правка
от E2E, а экспорт не фильтровался по seeded-маркеру.
**Причина.** Тесты рассчитывали на пустую таблицу `edits`; real E2E и
локальные прогоны используют ту же БД и не чистят edits. Правки E2E имеют
`human_edited=true`, поэтому фильтр `human_edited=false` их отсекал, а
`level=club` без даты — нет.
**Закрыт в итерации 73.** Симптом воспроизведён вставкой «посторонней»
правки (2 == 1 в обоих тестах), затем выборка изолирована точным днём сида:
`CLUB_DAY`/`GM_DAY` в `test_admin_exports.py` (v2-экспорт и аудит
cookie-сессии) и `date_from/date_to=2020-05-05` в job-тестах
(`test_create_job_runs_and_downloads`, `test_job_writes_audit_record`).
`test_engine_cache::cleanup` уже вызывает `_clear_cache()` перед проверкой.
С полной «посторонней» правкой в БД оба файла и `test_engine_cache.py`
проходят (33 passed); полный `pytest -q` — 1560 passed.
**Остаток.** Если real E2E когда-нибудь создаст правку ровно в день сида
(2026-10-20 или 2020-05-05), выборка снова расширится; даты зафиксированы
в прошлом, поэтому новые прогоны туда не попадают.

---

## KI-078 · Closed · Med · tests, auth

**Симптом.** `test_login_timing_does_not_reveal_email_existence` флейкует
под параллельной нагрузкой (сборка/тесты frontend рядом): медианы
dummy-Argon2id и реальной проверки расходятся больше чем в 2 раза.
**Причина.** 7 сэмплов на ветку и фиксированный порядок «existing →
unknown»: под CPU-нагрузкой тяжёлый хвост сдвигал медиану, второй запрос
пары всегда платил за кэш/аллокатор после первого Argon2.
**Закрыт в итерации 74.** Симптом воспроизведён 4 CPU-процессами
(`ratio=2.03`), затем тест переведён на 21 сэмпл на ветку, прогрев ×2 и
чередование порядка веток по чётности итерации. Структурная гарантия
остаётся в unit-тестах: dummy-хеш и реальный хеш имеют одинаковые
параметры Argon2id, а вход по неизвестному email вызывает verify по
dummy-хешу. Под той же 4-ядерной нагрузкой — 6/6 прогонов зелёные;
полный `pytest -q` — 1560 passed.
**Остаток.** Тест по-прежнему wall-clock: на машине с экстремальной
нагрузкой возможны выбросы, но реальная регрессия (dummy перестал
вызываться) даёт разницу в сотни раз и ловится с запасом.

---

## KI-079 · Closed · High · ci, release

**Симптом.** При push тега `v1.6.0` workflow не запускался: job
`publish-docker` с условием `startsWith(github.ref, 'refs/tags/v')` не
появлялся, GHCR-образ не публиковался.
**Причина.** `on.push` содержал только `branches: [main]`; GitHub Actions
не запускает workflow на тег, если tags не перечислены.
**Обход / текущее поведение.** Образ собирается job `docker`, но не
публикуется; релизный тег существует без GHCR-артефакта.
**План закрытия.** Добавлен `tags: ["v*"]` в `ci.yml`; после merge тег
`v1.6.0` переставлен на коммит с исправлением и запушен — job
`publish-docker` опубликовал `ghcr.io/iilmchat/ai-chess-annotator:v1.6.0`
(CI run `46275588879`, `publish-docker: success`).

