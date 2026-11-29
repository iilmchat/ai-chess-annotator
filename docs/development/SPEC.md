# 📋 Спецификация проекта: «Шахматный Анализатор-Комментатор с тремя уровнями ассистента»

## Оглавление

1. [Цель и видение](#1-цель-и-видение)
2. [Архитектура (7 модулей)](#2-архитектура-7-модулей)
3. [Три уровня ассистента](#3-три-уровня-ассистента)
4. [Схема базы данных (PostgreSQL)](#4-схема-базы-данных-postgresql)
5. [API (FastAPI, OpenAPI 3.1)](#5-api-fastapi-openapi-31)
6. [Системные промпты (черновики)](#6-системные-промпты-черновики)
7. [Технологический стек](#7-технологический-стек)
8. [Roadmap MVP (6 недель)](#8-roadmap-mvp-6-недель)
9. [Критерии приёмки](#9-критерии-приёмки)
10. [Non-functional](#10-non-functional)
11. [Открытые вопросы для DSH](#11-открытые-вопросы-для-dsh)
12. [Что отдать DSH первым делом](#12-что-отдать-dsh-первым-делом)

---

## 1. Цель и видение

Создать **веб-приложение с API**, которое принимает шахматную партию (PGN/FEN)
и возвращает **комментарий гроссмейстерского качества**, адаптированный под
один из трёх уровней пользователя: **новичок**, **клубный игрок**,
**гроссмейстер**.

Система должна:

- Опираться на **проверенные факты** (движок Stockfish + базы партий), а не
  на «фантазии» LLM.
- Генерировать **связный текст** через LLM, стилизованный под
  гроссмейстерские аннотации (в духе Рафаэля Лейтао).
- Работать как **stateless API** + отдельный **чат-клиент** для уточняющих
  вопросов.
- Иметь **гибридную модель развёртывания**: локальные модели для новичков,
  облако/локально для клуба, облако + RAG для гроссмейстеров.

---

## 2. Архитектура (7 модулей)

```text
┌─────────────────┐     ┌──────────────────────────────────────────┐
│  Web/Чат-клиент │────▶│  API Gateway (FastAPI/Go)                │
└─────────────────┘     └──────────────┬───────────────────────────┘
                                       │
        ┌──────────────────────────────┼──────────────────────────────┐
        ▼                              ▼                              ▼
┌───────────────┐            ┌──────────────────┐          ┌──────────────────┐
│ 1. Ingestion  │            │ 2. Engine Service│          │ 3. RAG Service   │
│  PGN/FEN      │            │  Stockfish/LC0   │          │  pgvector +      │
│  → нормализация│           │  MultiPV, глубина│          │  ChessBase/своя  │
└───────┬───────┘            └────────┬─────────┘          └────────┬─────────┘
        │                             │                             │
        ▼                             ▼                             ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                4. Motif Detector (эвристики + фичи движка)               │
│       слабые поля · проходные · открытые линии · тактические темы         │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   ▼
┌──────────────────────────────────────────────────────────────────────────┐
│           5. Policy Layer (детерминированный выбор хода под уровень)      │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   ▼
┌──────────────────────────────────────────────────────────────────────────┐
│           6. LLM Generation + Validator (все варианты → Stockfish)       │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                  7. Human-in-the-loop (правки → датасет)                  │
└──────────────────────────────────────────────────────────────────────────┘
```

### 2.1. Ingestion

- Вход: PGN, FEN, ручной ввод.
- `python-chess`: проверка легальности, ECO-классификация, детект
  транспозиций.
- Разметка фаз: дебют / миттельшпиль / эндшпиль (по числу фигур + номеру
  хода).

### 2.2. Engine Service

- **Stockfish** (основной) + **Leela Chess Zero** (для гроссмейстерского
  уровня).
- Параметры по уровням:
  - новичок: `depth=12`, MultiPV=1, ~0.2 сек/ход
  - клуб: `depth=18`, MultiPV=3, ~1 сек/ход
  - гроссмейстер: `depth=28+` или `movetime=5000ms`, MultiPV=5
- Для каждого хода: оценка (cp/mate), лучший ход, delta-оценка,
  единственность (best move = only move?), classification
  (blunder/mistake/inaccuracy/good/best/brilliant).

### 2.3. RAG Service

- **Источники**:
  - ChessBase Mega Database 2026 (11.7M партий, 114k+ с аннотациями) — при
    наличии лицензии.
  - Открытые аннотированные партии (Lichess Studies, открытые книги).
  - Своя растущая база через модуль 7.
- **Хранилище**: PostgreSQL + `pgvector`. Эмбеддинги позиций — через
  LM Studio `text-embedding-nomic-embed-text-v1.5` (768, L2); задел на
  `bge-m3` / `text-embedding-3-large`.
- **Retrieval**: top-k похожих позиций + их аннотации → передаются в LLM
  как «контекст гроссмейстера» (уровень `gm`, `RAG_TOP_K`). Для `club`
  retrieval опционален (`RAG_CLUB_ENABLED=false` по умолчанию) и использует
  уменьшенный `RAG_CLUB_TOP_K` (1–2) — SPEC §3, T-018.
- **Retrieval-кэш (T-018)**: `retrieval_cache` по SHA256 канонического FEN
  без номера хода; при попадании аннотации загружаются из `annotated_games`
  по сохранённым `top_k_ids` без вызова embedding-модели. TTL
  `RETRIEVAL_CACHE_TTL_DAYS=30`, ошибки кэша логируются и не ломают RAG.

### 2.4. Motif Detector

Комбинируем эвристики `python-chess` (материал, пешечная структура,
безопасность короля) + фичи движка (мобильность, контроль полей). На
выходе — структурированный JSON мотивов, привязанных к ходам.

### 2.5. Policy Layer (ключевая инновация)

**Детерминированная функция выбора «рекомендуемого хода под уровень»**, а
не просто топ-1 движка:

- **Новичок**: выбирается ход из top-3 движка, который **не является
  зевком** (delta ≤ 250 cp) и **соответствует базовым принципам**
  (развитие, центр, безопасность короля). Если top-1 нарушает принципы —
  берём следующий.
- **Клубный**: top-3, объясняем альтернативы, ищем тактические мотивы.
- **Гроссмейстер**: top-1 или top-line с длинными вариантами, объяснение
  стратегических нюансов.

### 2.6. LLM Generation + Validator

- Промпт получает **структурированный пакет**: ход, оценка до/после,
  лучший вариант, мотивы, retrieved-аннотации, целевой уровень.
- LLM (модель по уровню, см. §3) генерирует текст.
- **Валидатор**: каждый вариант из ответа прогоняется через Stockfish;
  нелегальные/ошибочные → автоматический retry с уточнением.
- **Семантическая проверка (KI-023, итерация 37):** помимо легальности
  SAN-ходов проверяются утверждения о позиции вида «фигура X на поле Y» и
  «связка фигуры Z» (RU + EN). Утверждение, неверное во всех известных
  позициях (mainline партии + PV-линии движка), отбраковывается; при
  остатке проблемы на последней попытке offending-предложения вырезаются
  вместо ответа 502. Геометрия связки, оценки и мотивы не проверяются —
  это отдельный слой (см. `app/commentary/semantic.py`).

### 2.7. Human-in-the-loop

- Веб-редактор: правки комментария, изменение глубины, добавление
  «изюминки».
- Правки → в **датасет для дообучения/настройки промптов** (LoRA для
  локальных моделей, few-shot для облачных).

---

## 3. Три уровня ассистента

| Параметр | Новичок | Клубный игрок | Гроссмейстер |
|---|---|---|---|
| **Движок** | Stockfish depth=12, 0.2с/ход | Stockfish depth=18, 1с/ход | SF depth=28+ / LC0, 5с/ход |
| **LLM** | Локальная лёгкая (Qwen3-1.7B / Gemma-3-4B, файнтюн) | Локальная средняя (Qwen3-8B / Llama-3.1-8B) с fallback в облачную mini при недоступности GPU (`BackendRouter`, T-123) | Облачная мощная (GPT-5 / Claude Sonnet / DeepSeek-V3.2) + RAG |
| **RAG** | Не нужен (базовые принципы) | Средний (похожие партии, статистика) | Полный (аннотации, история варианта, новинки) |
| **Стиль** | Простой язык, «почему это работает», акцент на типичные ошибки | Баланс тактики и стратегии, объяснение альтернатив | Профессиональный, тонкие нюансы, отсылки к истории |
| **Policy** | «Не зевок + принцип» | Top-3 + мотивы | Top-line + стратегия |
| **Стоимость/ход** | ~$0.0001 | ~$0.001 | ~$0.01–0.05 |

**Распределённый локальный инференс (LM Link).** Поддерживается связка
«локальный хост (AMD RX 9060 XT) → удалённый GPU-узел (NVIDIA RTX 3060 12 GB,
CUDA)» через **LM Studio / LM Link**: приложение обращается к LM Studio на
локальном хосте, а LM Link выполняет вывод на удалённом GPU-узле. Для всех
уровней ассистента это по-прежнему локальный инференс — партии не уходят во
внешнее облако (см. §10). Обучение `v4-7B` выполняется на удалённом узле
(T-104b), готовый GGUF загружается в LM Studio и отдаётся через LM Link;
конфигурация — `GPU_TRAINING_GUIDE.md` §6.3. Маршрутизация бэкендов и fallback
описаны в `BackendRouter` (T-123/T-125), адрес бэкенда — `LLM_LOCAL_BACKEND_URL`
(см. [DEPLOYMENT_GPU_TUNNEL.md](DEPLOYMENT_GPU_TUNNEL.md)).

---

## 4. Схема базы данных (PostgreSQL)

```sql
-- Пользователи и уровни
users(id, email, level ENUM('beginner','club','gm'),
      role ENUM('user','admin','auditor') DEFAULT 'user',
      tier VARCHAR(16) DEFAULT 'free' CHECK (tier IN ('free','pro')),
      stripe_customer_id VARCHAR(255) UNIQUE,  -- T-083
      is_active BOOL DEFAULT true,
      is_verified BOOL DEFAULT true,  -- регистрация пишет false (KI-041)
      password_hash TEXT, last_login_at, created_at)

-- Партии
games(id, user_id, pgn TEXT, eco_code, phase_breakdown JSONB,
      analysis_level ENUM('beginner','club','gm') DEFAULT 'club',
      analysis_time_ms INT, created_at)

-- Анализ по ходам
moves(id, game_id, ply, san, fen, eval_cp, eval_mate,
      best_move_san, delta_cp, classification,
      engine_depth, multipv JSONB)

-- Мотивы (привязка к ходам)
motifs(id, move_id, type, description, importance SMALLINT)

-- Аннотированные партии (для RAG)
annotated_games(id, source, pgn, white, black, event, year,
                annotation_text TEXT, embedding vector(768))

-- Retrieval-кеш
retrieval_cache(id, fen_hash, top_k_ids INT[], created_at)

-- Комментарии (сгенерированные)
commentaries(id, game_id, user_id, level, text TEXT, model,
             tokens_in, tokens_out, cost_usd, validated BOOL,
             human_edited BOOL, created_at)

-- Правки (для датасета дообучения)
edits(id, commentary_id, original_text, edited_text, user_id,
      editor_id, created_at)

-- Промпты уровней (T-029, итерация 17)
prompts(id, level VARCHAR(32) UNIQUE, content TEXT,
        version INT, updated_at TIMESTAMPTZ)

-- Аудит действий (T-035, итерация 18): append-only + hash-chain
audit_logs(id, timestamp, actor, action, target_id,
           details JSONB, prev_hash, current_hash)

-- Semantic cache (T-032, итерация 19; KI-034/T-032b, итерация 66):
-- exact + vector поиск. prompt_hash включает analysis_hash главной линии
-- и фактов; комментарий целой партии ищется только exact, semantic — чат
semantic_cache(id, fen_hash, fen_embedding vector(768), level,
               prompt_hash, response_text TEXT, created_at)

-- Кэш результатов движка (T-108, итерация 30)
engine_cache(id, fen_hash, engine_version, depth, multipv,
             lines JSONB, created_at)

-- Фоновые выгрузки датасета (KI-050, итерация 31)
export_jobs(id, status VARCHAR(16) CHECK (queued|running|done|failed),
            actor, filters JSONB, file_path TEXT, file_size BIGINT,
            sha256, rows_exported INT DEFAULT 0, error TEXT,
            created_at, started_at, finished_at)

-- LLM-as-judge (T-039, итерация 22)
llm_evaluations(id, model, level, accuracy_score, usefulness_score,
                style_score, created_at)
```

### 2.3. История и лимиты

- `GET /v1/games?limit=20` — последние партии: `id`, `white`, `black`,
  `event`, `level`, `created_at`.
- `GET /v1/users/me/usage` — `tier`, `used_tokens`, `limit_tokens`,
  `remaining_tokens`, `reset_at`, `enabled`; субъект — `user:{id}` из JWT
  или IP, тир — `users.tier` (T-083); `PRO_IPS` больше не действует.
- `POST /v1/billing/create-checkout-session` — JWT: найти/создать Stripe
  Customer, вернуть `{url}` Checkout Session на подписку Pro; уже
  `pro` → 409 `already_subscribed`.
- `POST /v1/billing/create-portal-session` — JWT: вернуть `{url}` Stripe
  Customer Portal; без `stripe_customer_id` → 409.
- `POST /v1/billing/webhook` — события Stripe без JWT, только при валидной
  подписи `Stripe-Signature`: `checkout.session.completed` →
  `tier='pro'`, `customer.subscription.deleted` → `tier='free'`.
- `POST /v1/chat` и `/v1/chat/stream` принимают `history` (до 20 реплик
  `user`/`assistant`) и `language` (`ru`/`en`, T-106/KI-058);
  user-реплики повторно проверяются guardrails.
- `selected_ply` (T-072) — полуход, который пользователь сейчас смотрит на
  доске (`0` — стартовая позиция, `None` — контекста нет). Ход добавляется в
  user-промпт как «этот ход» (номер, цвет, SAN, оценка); отрицательные и
  отсутствующие в сохранённом анализе значения молча игнорируются, чтобы
  устаревшее состояние клиента не ломало чат.

**Индексы:** `moves(game_id, ply)`,
`annotated_games USING ivfflat (embedding vector_cosine_ops)`,
`retrieval_cache(fen_hash)`, `engine_cache(fen_hash, engine_version, depth,
multipv)` — уникальный ключ кэша движка + `engine_cache(created_at)` для
чистки по TTL; `export_jobs(created_at)` — список последних джоб,
`export_jobs(status, created_at)` — поиск выполняющихся.

---

## 5. API (FastAPI, OpenAPI 3.1)

| Метод | Endpoint | Описание |
|---|---|---|
| `POST` | `/v1/analyze` | Принимает PGN/FEN, `level` и опционально `deadline_ms` (T-137), возвращает структурированный анализ (moves, evals, motifs), `engine_wall_time_ms` и `budget_exceeded`. **Без LLM** — быстро. |
| `POST` | `/v1/commentary` | Принимает `analysis_id` или PGN, `level`, `style`, `language` (`ru`/`en`, T-106), возвращает сгенерированный комментарий. |
| `POST` | `/v1/chat` | Чат по партии: `{analysis_id, message, language?, selected_ply?}` → ответ LLM с проверкой вариантов; `selected_ply` — выбранный на доске полуход (T-072). |
| `GET` | `/v1/games/{id}` | Метаданные партии и сохранённые комментарии. |
| `PATCH` | `/v1/commentaries/{id}` | Правка комментария (human-in-the-loop). |
| `GET` | `/v1/commentaries/{id}/export/pdf` | PDF-экспорт комментария: шапка партии, ходы, текст; диаграмма финальной позиции и критических моментов при доступном `cairosvg` (T-107/T-107b); query `language` (`ru`/`en`) — язык подписей (T-106/KI-058); `Content-Disposition: attachment`. |
| `GET` | `/v1/admin/exports/edits.jsonl` | Streaming-выгрузка датасета правок в NDJSON (admin/auditor, JWT или cookie админки). |
| `POST` | `/v1/admin/exports/jobs` | Создать фоновую выгрузку (202): фильтры как у стрима; только admin/legacy (KI-050). |
| `GET` | `/v1/admin/exports/jobs[/{id}]` | Список/статус джоб выгрузки (`queued/running/done/failed`, download_url). |
| `GET` | `/v1/admin/exports/jobs/{id}/download` | Скачать готовый JSONL (409 — не готово, 410 — файл вне `EXPORT_DIR`). |
| `POST` | `/v1/ingest` | Загрузка аннотированных партий в RAG (админ). |
| `GET` | `/v1/health` | Healthcheck движка, БД, LLM (всегда 200, статус в теле — обратная совместимость). |
| `GET` | `/v1/live` | Liveness: процесс жив, без проверки зависимостей (KI-066). |
| `GET` | `/v1/ready` | Readiness: БД/Redis/Stockfish; 200 при готовности, 503 `not_ready` с перечнем компонентов. |
| `DELETE` | `/v1/users/me` | GDPR: удаление аккаунта и всех данных пользователя (партии, ходы, мотивы, комментарии, правки, аудит); только владелец (T-139). |
| `GET` | `/v1/users/me/export` | GDPR: экспорт данных пользователя — собирает ZIP в `EXPORT_DIR` и возвращает подписанную ссылку с коротким TTL и отдельным scope (T-139/KI-057). |
| `GET` | `/v1/users/me/export/download?token=...` | GDPR: скачивание архива по подписанной ссылке, **без JWT/cookie**; TTL `EXPORT_LINK_TTL_MIN` (15 мин), scope `export:download`, подмена/просрочка → 401 `export_link_invalid`. |

**Аутентификация:** JWT (`POST /auth/register|login|refresh|logout`,
`GET /auth/me`; access 15 мин + refresh 7 дней; заголовок
`Authorization: Bearer <access>`). Refresh-токен передаётся в
HttpOnly-cookie (`SameSite=Lax`, `Path=/auth`, `Secure` в prod), при logout
его `jti` уходит в Redis-denylist, а ротация инвалидирует прежний refresh;
не-браузерные клиенты могут передать refresh в теле. Пароли —
**Argon2id** (`argon2-cffi`), legacy bcrypt-хеши перехешируются при входе.
**Email (KI-041, KI-055):** регистрация создаёт `is_verified=false` и
письмо (`MockEmailSender`); ссылка ведёт на frontend
`/verify-email?token=...`, страница вызывает
`GET /auth/verify-email?token=...` и ставит флаг; `/v1/analyze` и
`/v1/commentary` для неподтверждённых → 403 `email_not_verified`
(admin/auditor bypass), UI показывает экран «Подтвердите email».
`POST /auth/forgot-password` (202 без раскрытия email) и
`POST /auth/reset-password` (Argon2id, токен одноразовый) с UI-формами
`/forgot-password` и `/reset-password`; `POST /auth/logout-all` пишет
`revoked_before:<user_id>`
(Unix-ms), и `/auth/refresh` отклоняет все refresh с `issued_at` не позже
маркера; кнопка «Выйти со всех устройств» — в меню профиля. Роли
`user/admin/auditor` (enum `admin_role`); `/admin` принимает
access JWT admin/auditor. Чтение/запись партий, ходов,
комментариев и чата — с изоляцией по владельцу: обычный пользователь
видит только свои `games`, администратор — все; чужой id неотличим от
несуществующего (404). **Rate limiting:** через Redis (в т.ч.
`/auth/login|register|forgot-password|reset-password|logout-all`).
**Язык комментария (T-106):** поле `language` (`ru`/`en`) → заголовок
`Accept-Language` → `DEFAULT_LANGUAGE` (по умолчанию `ru`); для `en`
используются `app/prompts/<level>_en.txt`, факт-пакет остаётся русским
(промпт требует перевести подписи, сохранив SAN/оценки).
**Локализация ошибок (KI-058):** `Accept-Language: en` отдаёт английский
`detail` для известных кодов (`app/i18n.py`); по умолчанию — исходный
русский текст, неизвестный код — без перевода, `internal_error` (500) не
переводится никогда; `code` от языка не зависит.
**FinOps (T-083):** дневной бюджет токенов считается по `user:{id}` из
JWT, анонимно — по IP; тир (`free` 50k / `pro` 500k) читается из
`users.tier` в БД, а не из роли/PRO_IPS. Ошибка БД → безопасный `free`.
**Billing (T-083):** Stripe Checkout (подписка, `mode=subscription`,
`STRIPE_PRICE_ID`), Customer Portal и webhook с обязательной проверкой
подписи (`stripe.Webhook.construct_event`). `APP_BASE_URL` задаёт
success/cancel/return URL; клиент не может подменить redirect. Без
`STRIPE_SECRET_KEY`/`STRIPE_PRICE_ID` billing-эндпоинты отвечают 503
`billing_not_configured`, приложение работает.

**GDPR (T-139, RULES §7.3, реализовано в итерации 67):** `DELETE /v1/users/me`
удаляет аккаунт и связанные данные (games/moves/motifs/commentaries/edits/
usage/llm_calls) явными `DELETE` в одной транзакции (FK `SET NULL` не оставляет
«бесхозных» строк) и пишет `user.delete` в аудит до удаления пользователя;
`GET /v1/users/me/export` собирает ZIP (profile/games/moves/motifs/
commentaries/edits/llm_calls/usage_daily/manifest) и возвращает подписанную
ссылку с TTL 15 минут и scope `export:download`; `GET /v1/users/me/export/
download` отдаёт архив без JWT. С той же подписью выдаётся `download_url`
админских `export_jobs` (KI-057). Оба эндпоинта создания/удаления требуют JWT
и доступны только владельцу; владелец берётся из токена, не из пути/тела.

---

## 6. Системные промпты (черновики)

### 6.1. Новичок

```text
Ты — терпеливый тренер для начинающих. Объясняй ходы простым языком,
без сложной терминологии. Фокусируйся на: (1) безопасности короля,
(2) развитии фигур, (3) контроле центра, (4) типичных ошибках новичков.

Для каждого ключевого хода:
- Что произошло?
- Почему это хорошо/плохо?
- Какой принцип здесь работает?
- Что было бы лучше и почему?

ЗАПРЕЩЕНО выдумывать варианты. Используй только факты из пакета.
```

### 6.2. Клубный игрок

```text
Ты — гроссмейстер-комментатор для игроков уровня 1800–2200.
Балансируй тактику и стратегию. Объясняй альтернативы, переломные
моменты, типовые планы. Ссылайся на статистику из базы, если она есть.

Для каждого ключевого хода: оценка, лучший вариант, мотив,
альтернатива, типовой план в этой структуре.

Все варианты — только из пакета. Формат: как у Рафаэля Лейтао.
```

### 6.3. Гроссмейстер

```text
Ты — гроссмейстер, пишущий для гроссмейстеров. Используй
профессиональную терминологию, тонкие стратегические нюансы,
отсылки к истории варианта (если есть в retrieved-контексте).

Формат: ход → оценка → вариант → стратегическая идея →
исторический контекст / новинка.

Стиль: сдержанный, ироничный, как у Лейтао/Каспарова.
Все варианты валидируются движком перед отправкой.
```

---

## 7. Технологический стек

| Слой | Выбор |
|---|---|
| **Backend** | Python 3.12 + FastAPI, `python-chess`, `stockfish` (py), `asyncio` |
| **Движки** | Stockfish 17+, Leela Chess Zero (по уровню) |
| **LLM** | Локально: vLLM + Qwen3 / Llama-3.1. Облако: DeepSeek-V3.2 / GPT-5 / Claude Sonnet |
| **RAG** | PostgreSQL + `pgvector`, LM Studio `nomic-embed` 768 (bge-m3 — задел) |
| **Кэш/очереди** | Redis + Celery (или `arq`) |
| **Frontend** | React / Next.js + SSE для стриминга |
| **Инфра** | Docker Compose (dev), Kubernetes (prod), GitHub Actions CI/CD |
| **Мониторинг** | Prometheus + Grafana, Sentry, OpenTelemetry |
| **Секреты** | Vault / SOPS |

---

## 8. Roadmap MVP (6 недель)

| Неделя | Задачи | Milestone |
|---|---|---|
| 1 | Ingestion + Stockfish-сервис + `/v1/analyze` | Партия разбирается, evals возвращаются |
| 2 | Motif Detector + Policy Layer (3 уровня) | Детерминированный выбор хода под уровень |
| 3 | LLM-обёртка + промпты + Validator | Первый сгенерированный комментарий |
| 4 | RAG: схема БД, ingest 100–200 партий, retrieval | Комментарий с контекстом |
| 5 | Веб-клиент + чат + `/v1/chat` | End-to-end сценарий |
| 6 | Human-in-the-loop, метрики, 30–50 тестовых партий, деплой | Прод-бета |

---

## 9. Критерии приёмки

1. **Фактическая точность**: 100% вариантов в комментарии легальны и
   валидированы Stockfish (автотест).
2. **Уровневая адаптация**: слепой тест 10 шахматистов — 80%+ правильно
   определяют целевой уровень комментария.
3. **Покрытие ключевых моментов**: система находит все ходы с
   delta ≥ 200 cp (blunder/mistake) — recall ≥ 95% на тестовом наборе.
4. **Стиль**: LLM-as-judge сравнение с эталонными комментариями Лейтао —
   не ниже 7/10.
5. **Латентность**: `/v1/analyze` ≤ 30 сек на партию из 40 ходов
   (уровень «клуб»).
6. **Стоимость**: средний комментарий «новичок» ≤ $0.005,
   «гроссмейстер» ≤ $0.10.

---

## 10. Non-functional

- **Приватность**: партии пользователей не уходят в облако при уровне
  «новичок» (локальная LLM). Для «гроссмейстера» — опция «только
  локально». Для «клубного» разрешён fallback в DeepSeek только при
  недоступности локальной LLM (`BackendRouter`, T-123); при доступном GPU
  партия не покидает хост.
- **Распределённый локальный инференс (LM Link)**: локальный хост (AMD RX 9060
  XT) подключается к удалённому GPU-узлу (NVIDIA RTX 3060 12 GB, CUDA) через
  LM Studio / LM Link — это расширение локального бэкенда из §3, а не облачный
  провайдер. Обучение `v4-7B` выполняется на удалённом узле (T-104b), инференс
  GGUF — через LM Studio / LM Link. При недоступности узла сохраняется прежний
  fallback `BackendRouter` → DeepSeek для уровня «клуб» по настройкам
  приватности; «новичок» остаётся локальным, «гроссмейстер» — облачным
  (T-123/T-125). Конфиг и порядок описаны в `DEPLOYMENT_GPU_TUNNEL.md`.
- **GDPR**: право на удаление и экспорт данных реализовано через
  `DELETE /v1/users/me` и `GET /v1/users/me/export` (§5, T-139).
- **Масштабирование**: горизонтательное, stateless API, движки в пуле.
- **Отказоустойчивость**: fallback локальная LLM → облачная; кэш
  retrieval.
- **Admin Control Plane**: защищённая панель `/admin` (`starlette-admin`)
  с ролями `user` / `admin` / `auditor`; управление `annotated_games` и
  `commentaries`, версионирование промптов, выгрузка `edits`, аудит.
  Админ-операции недоступны через публичный API без роли.
- **Observability (LLMOps)**: сквозной `trace_id` (W3C Trace Context) от
  HTTP-запроса до вызова LLM, валидатора и RAG; OTel-спаны с экспортом
  OTLP; durable-запись `llm_calls` (`model`, `tokens_in/out`,
  `cost_usd`, `latency_ms`, `cache_hit`, `status`); дашборды p50/p95,
  error rate и стоимости; PII в трейсы не попадает. Стек —
  `docker-compose.observability.yml`: OTel Collector → Tempo (трейсы) и
  Prometheus (метрики) → Grafana (провижининг datasource'ов и дашборда
  `chessannotator-observability`); HTTP-спан несёт `http.route` и
  `http.status_code` для spanmetrics.
- **FinOps**: контроль стоимости и токенов на пользователя/IP/глобально
  (день/месяц), бюджеты в `system_settings`, ответ `429` при исчерпании,
  учёт `cost_usd` по прайсу модели, алерты 80/100% бюджета и отчёт
  «стоимость на комментарий/уровень».
- **Единый контракт ошибок (KI-067, итерация 68):** все ответы об ошибках —
  `{"detail","code"}`, включая 422 валидации и 404/405 роутинга; `X-Request-Id`
  эхо-возвращается для корреляции с логами. Локализация `detail` — по
  `Accept-Language`; `code` и статус от языка не зависят.
- **Надёжность API (итерация 68):** `/v1/live` и `/v1/ready` разделяют liveness
  и readiness; дорогие POST (`/analyze`, `/commentary`, `/chat`) поддерживают
  `Idempotency-Key` с TTL 24 ч — повтор не запускает Stockfish/LLM и не
  списывает токены дважды; SSE-маршруты исключены.
- **Бюджет анализа (T-137):** `deadline_ms` в настройках и запросе
  `/v1/analyze`; при приближении к лимиту movetime/depth убывают, абсолютный
  потолок поиска считается после получения движка из пула. Реальное wall-time
  уходит в `engine.analyze.latency` / `engine.analyze.deadline_exceeded`,
  чтобы кэш не маскировал просадки.
- **Логи (KI-069):** structlog + `JSONRenderer`, уровень из `Settings.log_level`,
  `trace_id/span_id` из contextvars в каждой строке.
- **Атрибуция в комментарии (T-135):** утверждения «мотив X на ходу N» и
  «лучший ход Y» сверяются с `MoveAnalysis.motifs`, `best_move_san` и
  `lines[0].pv`; при расхождении — retry, на последней попытке предложение
  вырезается. Без ссылки на ход утверждение не проверяется (защита от FP).
- **Бенчмарк мотивов (T-136):** `hanging_piece`/`fork` на 26 размеченных
  позициях, CI-порог precision/recall 80%; отчёт `MOTIF_BENCHMARK.md`.

Детали схемы, админки, трейсинга и guardrails —
[DESIGN_ADMIN_AND_OPS.md](DESIGN_ADMIN_AND_OPS.md).

---

## 11. Открытые вопросы для DSH

1. Лицензия ChessBase — есть или использовать открытые аннотации?
2. Приоритетное облако для LLM (DeepSeek / OpenAI / Anthropic)?
3. Нужен ли on-prem вариант «из коробки» или достаточно Docker Compose +
   K8s-манифестов?
4. Языковая локализация комментариев (русский / английский / оба)?

---

## 12. Что отдать DSH первым делом

1. Этот документ как `SPEC.md`.
2. `pyproject.toml` с зависимостями из §7.
3. `docker-compose.yml` (Postgres+pgvector, Redis, Stockfish-контейнер,
   FastAPI, vLLM).
4. Скелет FastAPI с заглушками всех эндпоинтов из §5.
5. Тестовый набор: 5 PGN (включая вашу партию `1.d4 Nf6 ... 27.Bg6+ 1-0`)
   + ожидаемые ключевые моменты.
6. Промпты из §6 как `prompts/beginner.txt`, `prompts/club.txt`,
   `prompts/gm.txt`.