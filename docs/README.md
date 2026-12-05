# Документация ChessAnnotator

Навигационный хаб. Здесь — что читать в каком порядке и что ещё не написано.
Правило: каждый новый документ попадает в этот индекс **в том же коммите**,
где он создан (`RULES.md` §5).

---

## С чего начать

| Роль | Порядок чтения |
| :--- | :--- |
| **Новый разработчик** | [README.md](../README.md) → [GETTING_STARTED.md](development/GETTING_STARTED.md) → [SPEC.md](development/SPEC.md) → [RULES.md](development/RULES.md) → [TODO.md](../TODO.md) |
| **AI-ассистент (DSH)** | [PROMPT_CURRENT.md](development/PROMPT_CURRENT.md) → [RULES.md](development/RULES.md) → [SPEC.md](development/SPEC.md) → [TODO.md](../TODO.md) → [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |
| **Ревьюер** | [RULES.md](development/RULES.md) §10 (чек-лист) → [RELEASES.md](development/RELEASES.md) → отчёты итерации |
| **Продукт / заказчик** | [SPEC.md](development/SPEC.md) §1–§3, §9 → [CHANGELOG.md](CHANGELOG.md) → [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |

---

## Существующие документы

### Продукт и архитектура

| Документ | Что внутри |
| :--- | :--- |
| [SPEC.md](development/SPEC.md) | **Источник истины:** цель, 7 модулей, три уровня, схема БД, API, промпты, стек, roadmap, критерии приёмки, non-functional |
| [ARCHITECTURE.md](development/ARCHITECTURE.md) | Фактическая архитектура v1.0.0: C4-диаграммы (Context/Container), модули, потоки данных, API, БД, локализация, frontend, Docker |
| [DESIGN_ADMIN_AND_OPS.md](development/DESIGN_ADMIN_AND_OPS.md) | Production hardening: админ-панель, prompt registry, OTel-трейсинг, FinOps, semantic cache, guardrails, audit (T-028…T-035) |
| [GETTING_STARTED.md](development/GETTING_STARTED.md) | Разворачивание за ~20 минут: Docker, venv, миграции, uvicorn, фронтенд, troubleshooting |
| [DEPLOYMENT_GPU_TUNNEL.md](development/DEPLOYMENT_GPU_TUNNEL.md) | Деплой на облачный VPS (Selectel) + обратный SSH-туннель до домашней GPU (LM Studio): sshd `GatewayPorts`, проверка из контейнера, `LLM_LOCAL_*`, fallback в DeepSeek, troubleshooting, rollback (T-123/T-126, итерация 59) |
| [V4_EVAL_GUIDE.md](development/V4_EVAL_GUIDE.md) | Финальный eval v4: сохранение baseline v3, переключение `.env` (LoRA/GGUF), прогон `evaluate_llm.py`, проверка fallback, сравнение `compare_evals.py` (T-129, итерация 62) |
| [../TODO.md](../TODO.md) | Последовательность задач T-001…T-119 с зависимостями, DoD и оценками |

### Пользователю и QA

| Документ | Что внутри |
| :--- | :--- |
| [user_guide/USER_GUIDE.md](user_guide/USER_GUIDE.md) | Сценарий: PGN → доска → комментарий → правка → чат |
| [user_guide/ASSISTANT_LEVELS.md](user_guide/ASSISTANT_LEVELS.md) | Чем отличаются новичок / клуб / гроссмейстер |
| [qa/MANUAL_TESTING_GUIDE.md](qa/MANUAL_TESTING_GUIDE.md) | Ручные кейсы и чек-лист приёмки MVP |

### Правила и процесс

| Документ | Что внутри |
| :--- | :--- |
| [RULES.md](development/RULES.md) | Ветки и коммиты, код (ruff/mypy/async/SQLAlchemy), тесты, документация, итерации, безопасность, LLM/движок, блокеры, чек-лист, окружение (§11), формат отчётов (§12) |
| [PROMPT_CURRENT.md](development/PROMPT_CURRENT.md) | Актуальные системные инструкции для DSH + метрики на момент синхронизации |
| [PROMPT_FOR_DSH.md](development/PROMPT_FOR_DSH.md) | Исходная версия инструкций (источник для `PROMPT_CURRENT.md`) |
| [RELEASES.md](development/RELEASES.md) | Журнал итераций и шаблон отчёта |
| [reports/iteration-1/](development/reports/iteration-1/) | Пошаговые отчёты итерации 1 (STEP-01…STEP-11) |
| [reports/iteration-2/](development/reports/iteration-2/) | Пошаговые отчёты итерации 2 — Ingestion (STEP-01…STEP-05) |
| [reports/iteration-3/](development/reports/iteration-3/) | Пошаговые отчёты итерации 3 — Engine Service (STEP-01…STEP-04) |
| [reports/iteration-4/](development/reports/iteration-4/) | Пошаговые отчёты итерации 4 — API `/v1/analyze` и пул (STEP-01…STEP-04) |
| [reports/iteration-5/](development/reports/iteration-5/) | Пошаговые отчёты итерации 5 — мотивы и Policy (STEP-01…STEP-04) |
| [reports/iteration-6/](development/reports/iteration-6/) | Пошаговые отчёты итерации 6 — API и LLM-адаптер (STEP-01…STEP-04) |
| [reports/iteration-7/](development/reports/iteration-7/) | Пошаговые отчёты итерации 7 — промпты и валидатор (STEP-01…STEP-04) |
| [reports/iteration-8/](development/reports/iteration-8/) | Отчёты итерации 8 — комментарий (STEP-01…STEP-02) |
| [reports/iteration-9/](development/reports/iteration-9/) | Отчёты итерации 9 — RAG (STEP-01…STEP-02) |
| [reports/iteration-12/](development/reports/iteration-12/) | Отчёты итерации 12 — сброс БД, ingest, PATCH и чат (STEP-01…STEP-04) |
| [reports/iteration-14/](development/reports/iteration-14/) | Отчёты итерации 14 — LLM-eval, Docker production, документация MVP |
| [reports/iteration-15/](development/reports/iteration-15/) | Отчёт итерации 15 — синхронизация UI и SSE |
| [reports/v0.1.0/](development/reports/v0.1.0/) | Отчёты итераций 16–24 (админка, кэш, auth; `ITERATION-24.md` — JWT и изоляция данных) |
| [reports/v0.8.0/](development/reports/v0.8.0/) | Отчёт итерации 31 — observability-стек, диаграмма доски в PDF, фоновая выгрузка (T-107b/T-109b/KI-050) |
| [reports/v0.9.0/](development/reports/v0.9.0/) | Отчёт итерации 32 — auth finalization (KI-041) и arq-воркер (KI-053) |
| [reports/v0.10.0/](development/reports/v0.10.0/) | Отчёт итерации 33 — frontend auth-UX (KI-055) и retention экспортов (KI-054) |
| [reports/v0.11.0/](development/reports/v0.11.0/) | Отчёт итерации 34 — security review (T-110), GHCR (T-027), English prompts (T-106), Grafana alerts (T-113) |
| [reports/v1.0.0/](development/reports/v1.0.0/) | Отчёт итерации 35 — финализация v1.0.0: английские PDF/чат/ошибки API (KI-058), `/history` плейсхолдер, admin `export_jobs`, blind-test script, финальные docs (`ITERATION-35.md`) |
| [reports/v1.5.0/](development/reports/v1.5.0/) | Отчёты итераций 46–66: LoRA/данные, eval v3/v4, судья, подготовка v4, кэш экспорта, семантика оценок, SEE, тесты Policy и закрытие KI-030 (`ITERATION-65.md`), изоляция semantic cache и `retrieval_cache` (`ITERATION-66.md`) |
| [reports/v1.5.0/ITERATION-66.md](development/reports/v1.5.0/ITERATION-66.md) | Итерация 66: KI-034 (утечка контекста чужой партии) и T-018 (`retrieval_cache`), 7 разделов по RULES §2.18 |
| [reports/v1.2.0/ITERATION-66-INFRA.md](development/reports/v1.2.0/ITERATION-66-INFRA.md) | Итерация 66 (infra): обучение v4-7B на RTX 3060 12 GB, GGUF и eval; ранбук и ограничения (T-104b) |
| [reports/LLM_EVAL_V4_7B.md](development/reports/LLM_EVAL_V4_7B.md) | LLM-as-judge: eval v4-7B — 3.20/10, CJK 0/5 после пост-фильтра (T-104b) |
| [reports/LLM_EVAL_V3_VS_V4_7B.md](development/reports/LLM_EVAL_V3_VS_V4_7B.md) | Сравнение v3 (3.60) → v4-7B (3.20), Δ −0.40 (T-104b) |
| [reports/LLM_EVAL.md](development/reports/LLM_EVAL.md) | LLM-as-judge: средние оценки по трём шкалам (T-023) |

### Состояние проекта

| Документ | Что внутри |
| :--- | :--- |
| [CHANGELOG.md](CHANGELOG.md) | История версий (Keep a Changelog), секции `[1.0.0]` и `[Unreleased]` |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | Реестр проблем KI-001…KI-061 со статусами, severity и планом закрытия (KI-034 Closed, KI-060 Open) |

### Тесты и данные

| Артефакт | Что внутри |
| :--- | :--- |
| [../tests/](../tests/) | `tests/integration/test_health.py` — healthcheck; `tests/unit/test_schema_metadata.py` и `tests/integration/test_schema_db.py` — схема БД (итерация 1; структура приведена к RULES §4.3 в итерации 75) |
| [../tests/unit/test_ingestion.py](../tests/unit/test_ingestion.py) | 33 теста ingestion: PGN/FEN, ECO, фазы, флаги хода, ошибки, повторы (T-007) |
| [../tests/unit/test_engine.py](../tests/unit/test_engine.py) | 27 тестов движка: классификация, профили, ошибки, интеграция с Stockfish (T-008) |
| [../tests/unit/test_engine_pool.py](../tests/unit/test_engine_pool.py) | 7 тестов пула: параллелизм, порядок, ошибки, закрытие (T-009) |
| [../tests/unit/test_rate_limit.py](../tests/unit/test_rate_limit.py) | 7 тестов rate limiting: окно, 429, fail-open, разделение по IP (T-009) |
| [../tests/unit/test_motifs.py](../tests/unit/test_motifs.py) | 13 тестов мотивов: проходные, слабые поля, линии, вилки/связки, мат (T-010) |
| [../tests/unit/test_policy.py](../tests/unit/test_policy.py) | 15 тестов Policy: gm/club/beginner, ранний ферзь, зевки (T-011) |
| [../tests/integration/test_api_analyze.py](../tests/integration/test_api_analyze.py) | 4 интеграционных теста `/v1/analyze`: SLA ≤ 30 с, БД, мотивы, multipv, `moves`/`recommended_move` (T-009…T-012) |
| [../tests/unit/test_llm.py](../tests/unit/test_llm.py) | 13 тестов LLM-адаптера на моках: маршрутизация, ретраи, таймаут, парсинг (T-013) |
| [../tests/integration/test_llm_live.py](../tests/integration/test_llm_live.py) | 2 живых теста: LM Studio (club) и DeepSeek (gm); скипаются без провайдера (T-013) |
| [../tests/unit/test_prompts.py](../tests/unit/test_prompts.py) | 11 тестов промптов и пакета фактов (T-014) |
| [../tests/unit/test_validator.py](../tests/unit/test_validator.py) | 14 тестов валидатора: SAN-регэксп, легальность, альтернативы (T-015) |
| [../tests/unit/test_warmup.py](../tests/unit/test_warmup.py) | 3 теста прогрева LLM при старте (KI-022) |
| [../tests/integration/test_generation.py](../tests/integration/test_generation.py) | Живой E2E: пакет фактов → LM Studio → валидатор (T-014/T-015) |
| [../tests/integration/test_api_commentary.py](../tests/integration/test_api_commentary.py) | 7 тестов `/v1/commentary`: реконструкция анализа, retry, 404/422, живой прогон (T-016) |
| [../tests/unit/test_rag.py](../tests/unit/test_rag.py) | 6 тестов хеш-эмбеддера (T-017) |
| [../tests/integration/test_rag.py](../tests/integration/test_rag.py) | 9 тестов: ingest, retrieval по FEN, `/v1/ingest`, RAG в gm-промпте (T-017) |
| [../tests/integration/test_api_commentaries_patch.py](../tests/integration/test_api_commentaries_patch.py) | 4 теста PATCH: правка, повторная правка, `edits`, 404/422 (T-021b) |
| [../tests/integration/test_api_chat.py](../tests/integration/test_api_chat.py) | 9 тестов чата: контекст, имена, retry, 404/422/502, живой прогон (T-022) |
| [../tests/integration/test_web_static.py](../tests/integration/test_web_static.py) | SPA из `web/dist` раздаётся FastAPI и не перехватывает `/v1` (T-025) |
| [../tests/integration/test_api_games.py](../tests/integration/test_api_games.py) | `GET /v1/games/{id}`: сохранённый анализ, `analysis_level`, `commentaries`, 404 (T-031) |
| [../tests/integration/test_streaming.py](../tests/integration/test_streaming.py) | SSE комментария/чата: delta→done, нелегальный ход→error, запись в БД (T-032) |
| [../tests/unit/test_auth.py](../tests/unit/test_auth.py) | 24 теста паролей/JWT: bcrypt, rotate/type/tamper/expiry, схемы, race 409 (T-041) |
| [../tests/integration/test_auth_api.py](../tests/integration/test_auth_api.py) | 15 тестов `/auth/*` с реальной авторизацией: register/login/refresh/me, 401/403/409/422 (T-041) |
| [../tests/integration/test_data_isolation.py](../tests/integration/test_data_isolation.py) | 11 тестов изоляции: user A/B/admin, list/get/commentary/chat/patch, legacy NULL-owner (KI-035) |
| [../tests/integration/test_usage_roles.py](../tests/integration/test_usage_roles.py) | 4 теста `/v1/users/me/usage`: free/pro по ролям и IP (T-041) |
| [../tests/unit/test_embeddings.py](../tests/unit/test_embeddings.py) | 21 тест эмбеддера на моках: батчи, размерность, EmbeddingError (salvage) |
| [../tests/integration/test_embeddings_live.py](../tests/integration/test_embeddings_live.py) | Живые LM Studio: 768-dim, норма, batch, ingest+retrieval (salvage) |
| [../tests/unit/test_ingest_pgn.py](../tests/unit/test_ingest_pgn.py) | CLI ingest: `--limit=10`, exit-коды, cp1251, DB-768 (salvage) |
| [../web/src/](../web/src/) | Frontend: `board.test.ts`/`pgn.test.ts` (FEN/chess.js), `api.test.ts` (SSE-парсер), `format.test.ts`, `authStore.test.ts`, `api.auth.test.ts` — 36 тестов (Vitest) |
| [../tests/fixtures/example.pgn](../tests/fixtures/example.pgn) | Партия Гукеш — Каймер (Прага 2024), `1.d4 Nf6 2.c4 e6 … 27.Bg6+ 1-0`, ECO `E21` |
| [../tests/fixtures/test_game.pgn](../tests/fixtures/test_game.pgn) | Та же партия с `Test White` / `Test Black` и без `[ECO]` — проверка метаданных и fallback-а ECO |
| [../tests/fixtures/README.md](../tests/fixtures/README.md) | Инварианты обеих фикстур (полуходы, результат, ECO, фазы) |

---

## Планируемые документы

Создаются позже (ссылки появятся вместе с файлами — сейчас их нет,
чтобы не было битых ссылок; см. KI-009):

| Документ | Задача | Назначение |
| :--- | :--- | :--- |
| `v0.1/DESIGN_V010.md` | T-017/T-019 | Дизайн-документ MVP: scope, схема, API, промпты |

---

## Соглашения по документам

1. **Язык** — русский; код, идентификаторы и коммиты — английский.
2. **Markdown** — GFM; оглавление обязательно для документов длиннее
   трёх разделов.
3. **Один факт — один источник.** `SPEC.md` владеет архитектурой,
   `RULES.md` — процессом, `TODO.md` — порядком работ. Остальные
   документы ссылаются, а не копируют.
4. **Даты** — `YYYY-MM-DD`, часовой пояс Europe/Moscow.
5. **Факты в отчётах** — только проверяемые: команда + фактический вывод,
   а не «работает».

---

## Отклонения окружения на текущей dev-машине

Продукт от них не зависит, но команды проверки отличаются
(подробности — [KNOWN_ISSUES.md](KNOWN_ISSUES.md)):

| Что | Канон | На машине итерации 1 | KI |
| :--- | :--- | :--- | :--- |
| HTTP-порт Redis | `127.0.0.1:6380` | `127.0.0.1:6381` (`REDIS_PORT`) | [KI-001](KNOWN_ISSUES.md#ki-001--open--low--infra-dev-env) |
| HTTP-порт API | `127.0.0.1:8000` | `127.0.0.1:8010` | [KI-002](KNOWN_ISSUES.md#ki-002--open--low--api-dev-env) |
| Stockfish | `STOCKFISH_PATH` в ENV | `D:\Tools\stockfish\stockfish.exe` | [KI-006](KNOWN_ISSUES.md#ki-006--open--low--engine-env) |

При этом Postgres — канонический `127.0.0.1:5434`, healthcheck:
`db / redis / stockfish = ok`, `llm = skipped`, общий статус `degraded`.
