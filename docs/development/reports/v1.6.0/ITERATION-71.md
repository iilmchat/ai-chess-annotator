# Итерация 71 — Security Hardening (KI-063, KI-064, KI-065)

**Дата:** 2026-12-05
**Статус:** ✅ завершена; версия не поднималась (изменения в `Unreleased`).
**Ветка:** `iter/71-security-hardening` от `main` @ `37a2311`.

## 1. Файлы (+/-)

**Созданы**
- `app/security/safe_http.py` — SSRF-защита: резолвинг всех A/AAAA,
  блокировка приватных адресов, DNS pinning, allowlist.
- `tests/unit/test_safe_http.py` — 13 тестов политики и транспорта.
- `tests/unit/test_request_identity.py` — 6 тестов XFF/актора аудита.

**Изменены**
- `app/config.py` — `outbound_allowed_hosts` + свойство; prod-валидаторы
  `AUTH_COOKIE_SECURE` и `POSTGRES_PASSWORD`.
- `app/llm/openai_client.py`, `app/rag/embedder.py` — создание клиентов
  через `create_safe_async_client`.
- `app/audit.py` — XFF только при `TRUST_FORWARDED_FOR`; актор из
  `request.state.user`/`admin_user`; `X-User-Id` не читается.
- `app/auth/deps.py` — проверенный пользователь кладётся в
  `request.state.user`.
- `app/api/ratelimit.py`, `app/main.py` — флаг `trust_forwarded_for` в
  middleware.
- `docker-compose.prod.yml` — `AUTH_COOKIE_SECURE: "true"`,
  `${POSTGRES_PASSWORD:?…}` вместо dev-дефолта.
- `.env.example` — `OUTBOUND_ALLOWED_HOSTS`, prod-комментарии.
- `tests/unit/test_config_security.py`, `tests/unit/test_rate_limit.py` —
  новые проверки и адаптация под доверенный XFF.
- `docs/KNOWN_ISSUES.md` (KI-063…065 → Closed, счётчики), `docs/CHANGELOG.md`,
  `docs/development/RELEASES.md`, `README.md`,
  `docs/development/PROMPT_CURRENT.md`.

## 2. Покрытие

- `test_safe_http.py`: публичный IP, приватный, loopback, mixed-ответ,
  allowlist хоста/IP, литералы, DNS-ошибка, pinning (`Host`/SNI), блокировка
  до сети, фабрика (`trust_env=False`).
- `test_request_identity.py`: XFF по умолчанию игнорируется, включается
  флагом, fallback `unknown`, актор из JWT, `X-User-Id` игнорируется,
  admin-сессия в приоритете.
- `test_config_security.py`: prod отвергает `AUTH_COOKIE_SECURE=false`,
  dev/короткий `POSTGRES_PASSWORD`; dev-дефолты остаются рабочими.
- `test_rate_limit.py`: подмена XFF без флага не создаёт новый ключ.
- Итог: **+23 теста**, всего 1560 passed.

## 3. Результаты

- `pytest -q`: **1560 passed, 17 skipped, 1 xfailed** (2:36).
- `ruff check app tests/...`: **0**; `mypy app`: **0** (strict, 100 файлов).
- Frontend не менялся: 251 passed, build ✓, coverage 71.74%.
- `docker compose -f docker-compose.prod.yml config` (с паролем) —
  `AUTH_COOKIE_SECURE: "true"`, пароль проброшен.

## 4. Smoke

1. `python -c "import app.main"` — приложение импортируется, admin
   инициализируется.
2. `resolve_and_validate("93.184.216.34", 443)` → `("93.184.216.34",)`.
3. `docker compose config` без `POSTGRES_PASSWORD` в окружении подхватывает
   dev-значение из локального `.env`; на prod-хосте `.env` обязателен, и
   приложение откажется стартовать с dev-паролем (fail-fast в `Settings`).
4. Юнит-тесты транспорта подтверждают, что при запрещённом адресе запрос
   не доходит до нижележащего транспорта.

## 5. Что не так

- Разрешён первый проверенный адрес (без Happy Eyeballs): при нескольких
  A/AAAA используется порядок резолвера, как и раньше у `httpx`.
- `trust_env=False` отключает прокси из окружения; при необходимости
  прокси его нужно задать явно через `SafeAsyncHTTPTransport`.
- Allowlist статичен: новый адрес SSH-туннеля требует
  `OUTBOUND_ALLOWED_HOSTS`.
- `OTEL_ENABLED` в prod не форсируется (не security-контроль).
- Живой VPS-деплой не проверялся: T-123/KI-076 — внешний блокер.
- KI-077/KI-078 (изоляция тестов, timing-flake) остаются открытыми.

## 6. Новые KI

Нет. Закрыты KI-063, KI-064, KI-065. Сводка реестра: **79 записей —
23 Open / 56 Closed**.

## 7. Обоснование

- **Транспорт, а не предварительная проверка.** `httpx` резолвит имя в
  момент соединения; проверка в вызывающем коде оставляла бы окно TOCTOU.
  Подмена хоста на проверенный IP с сохранением `Host`/SNI закрывает
  DNS-rebinding и сохраняет корректную TLS-проверку.
- **Allowlist явный.** Локальные бэкенды (LM Studio, SSH-туннель,
  `host.docker.internal`) не являются публичными, поэтому разрешаются
  только по списку `OUTBOUND_ALLOWED_HOSTS`; дефолт покрывает
  документированные варианты dev/prod.
- **Единая доверительная модель.** Rate limit, аудит и FinOps теперь
  используют один флаг `TRUST_FORWARDED_FOR`; идентичность для аудита
  берётся из проверенного JWT, а не из заголовка, который может подделать
  клиент.
- **Fail-fast в prod.** Ошибка конфигурации на старте дешевле утечки
  refresh-cookie или слабого пароля БД; dev/test сохраняют удобные
  дефолты.
