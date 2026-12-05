# Итерация 76 — TCP-транспорт движка (KI-013)

**Дата:** 2026-12-06
**Статус:** ✅ завершена; версия не поднималась (изменения в `Unreleased`).
**Ветка:** `iter/76-engine-transport` от `main` @ `591cb01`.

## 1. Файлы (+/-)

**Созданы**
- `app/engine/transport.py` — протокол `UciTransport`,
  `LocalUciTransport` (subprocess) и `TcpUciTransport`
  (`asyncio.open_connection`, порт по умолчанию 5000).
- `tests/unit/test_engine_transport.py` — 6 тестов на локальном
  UCI-эмуляторе (TCP не требует настоящего Stockfish).

**Изменены**
- `app/engine/service.py` — `_UciEngine` работает через транспорт;
  `_build_transport()` выбирает TCP по `STOCKFISH_HOST`; убрано сообщение
  «TCP-режим не реализован»; docstring обновлён.
- `docs/KNOWN_ISSUES.md` (KI-013 → Closed, счётчики 16/63),
  `docs/CHANGELOG.md`, `docs/development/RELEASES.md`, `README.md`,
  `docs/development/PROMPT_CURRENT.md`.

`EnginePool` не менялся: он создаёт `EngineService`, поэтому TCP-режим
получается автоматически.

## 2. Покрытие

- `test_engine_transport.py`: handshake `id name`/`uciok`, ответ на `go`
  с двумя MultiPV-линиями, запоминание версии движка, connection refused
  → `EngineNotFoundError`, EOF → `EngineError`, закрытое состояние
  (`send`/`readline` → `EngineError`, `close` идемпотентен), отсутствующий
  локальный бинарник → `EngineNotFoundError`.
- TCP-тест использует `Settings(stockfish_path="missing…", stockfish_host=
  "127.0.0.1", stockfish_port=<ephemeral>)` — доказывает, что TCP
  выбирается без локального бинарника.
- Итог: +6 тестов, всего **1574 passed**.

## 3. Результаты

- `pytest -q`: **1574 passed, 17 skipped, 0 xfailed** (148 с).
- `tests/unit/test_engine.py` + `test_engine_transport.py` — **33 passed**.
- `ruff check` изменённых файлов — 0.
- `mypy app` — 0 (strict, 100 файлов).
- Frontend не менялся: 260 passed, coverage 72.86%.

## 4. Smoke

1. `STOCKFISH_HOST=127.0.0.1`, отсутствующий `STOCKFISH_PATH` →
   `EngineService.analyze` идёт по TCP и получает MultiPV-линии.
2. Пул из `N` сервисов в TCP-режиме открывает `N` соединений; `socat
   ... fork` в docker-образе даёт каждому свой Stockfish.
3. Таймаут/обрыв закрывает канал; следующий запрос поднимает его заново.
4. Локальный режим не изменился: существующие engine-тесты зелёные.

## 5. Что не так

- Библиотека `stockfish` (py) остаётся неиспользуемой: не отдаёт PV-линии
  и управляемые таймауты; удаление — отдельная косметическая задача.
- Healthcheck не делает живой TCP-probe (`tcp-mode (not probed)`):
  доступность движка остаётся на деплое/мониторинге.
- Переподключение ленивое (на следующем запросе), фонового keep-alive нет.
- Живой VPS-деплой не проверялся — T-123/KI-076 остаётся внешним блокером.

## 6. Новые KI

Нет. Закрыт KI-013. Сводка реестра: **79 записей — 16 Open / 63 Closed**.

## 7. Обоснование

- **Общий UCI-сессионный слой.** Handshake, `go`, таймауты и перезапуск
  не дублируются: транспорт отвечает только за доставку строк, поэтому
  TCP и локальный режимы ведут себя одинаково.
- **Явный выбор по настройке.** `STOCKFISH_HOST` — единственный
  переключатель; локальный путь не требуется в TCP-режиме, что и
  проверяет тест с «отсутствующим» бинарником.
- **Тесты без внешнего движка.** Локальный asyncio-сервер эмулирует UCI,
  поэтому протокол проверяется детерминированно и в CI без Stockfish.
- **Ошибки разделены по смыслу.** Нет соединения/бинарика —
  `EngineNotFoundError` (конфигурация/инфраструктура), разрыв во время
  сессии — `EngineError` (движок).
