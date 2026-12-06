"""Rate limiting на Redis (T-009).

Простая фиксированная «минута» на ключ (IP + метод + путь):

```
current, ttl = EVAL hit.lua 1 key <window>
allowed = current <= limit
```

`INCR` и установка TTL выполняются одним Lua-скриптом (KI-015): процесс не
может умереть между `INCR` и `EXPIRE`, оставив ключ без TTL навсегда.
Скрипт также «лечит» уже существующий ключ без TTL (`TTL < 0`), поэтому
после сбоя старой версии счётчик не блокирует клиента бесконечно.

Почему не `slowapi`: одна зависимость вместо целого фреймворка, поведение
прозрачно (один Redis-вызов), лимит и окно — из настроек.

Почему middleware, а не dependency: лимит должен считать **все** запросы к
защищённому пути, включая те, что упадут на валидации тела (иначе Flood
невалидным JSON бесплатен). Healthcheck не защищается — мониторинг не
должен упираться в лимит.

Если Redis недоступен, по умолчанию запросы **пропускаются** (fail-open):
доступность анализа важнее защиты от флуда, а факт деградации виден в
healthcheck и логах. Для сценариев с SLA-требованием к защите есть
`RATE_LIMIT_FAIL_CLOSED=true`: тогда лимитер отвечает 503
`rate_limit_unavailable`, а не пропускает запрос.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, cast

import redis.asyncio as aioredis
import structlog
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

__all__ = ["RateLimitMiddleware", "RateLimitResult", "RedisRateLimiter"]

logger = structlog.get_logger(__name__)

#: Атомарный INCR + TTL (KI-015). `TTL < 0` — ключ без срока (старый сбой
#: между INCR и EXPIRE): ставим окно заново, чтобы клиент не завис навсегда.
_HIT_SCRIPT = """
local current = redis.call("INCR", KEYS[1])
local ttl = redis.call("TTL", KEYS[1])
if ttl < 0 then
  redis.call("EXPIRE", KEYS[1], ARGV[1])
  ttl = tonumber(ARGV[1])
end
return {current, ttl}
"""


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    """Результат одного обращения к лимитеру."""

    allowed: bool
    limit: int
    remaining: int
    reset_after_s: int


class RedisRateLimiter:
    """Счётчик запросов в Redis с фиксированным окном."""

    def __init__(
        self, client: aioredis.Redis, *, limit: int, window_s: int
    ) -> None:
        if limit < 1:
            raise ValueError("limit должен быть ≥ 1")
        if window_s < 1:
            raise ValueError("window_s должен быть ≥ 1")
        self._client = client
        self._limit = limit
        self._window_s = window_s

    @property
    def limit(self) -> int:
        return self._limit

    @property
    def window_s(self) -> int:
        return self._window_s

    async def hit(self, key: str) -> RateLimitResult:
        """Учесть запрос и сказать, можно ли его пропустить.

        Raises:
            Exception: любая ошибка Redis (middleware трактует её как
                fail-open либо 503 при `RATE_LIMIT_FAIL_CLOSED=true`).
        """
        # redis-py типизирует `eval` как `Awaitable[str]`, хотя Lua-скрипт
        # возвращает массив; типы upstream неточные, поэтому сужаем вручную.
        raw: list[int] = await cast(
            Any,
            self._client.eval(_HIT_SCRIPT, 1, key, str(self._window_s)),
        )
        current = int(raw[0])
        ttl = int(raw[1])
        if ttl < 0:
            # Скрипт уже поставил TTL; сюда можно попасть только при
            # нестандартном Redis-совместимом ответе — не отдаём клиенту
            # отрицательный Retry-After.
            ttl = self._window_s
        return RateLimitResult(
            allowed=current <= self._limit,
            limit=self._limit,
            remaining=max(0, self._limit - current),
            reset_after_s=max(1, ttl),
        )


class RateLimitMiddleware:
    """ASGI-middleware: лимит только для заданных `(method, path)`."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        protected: Iterable[tuple[str, str]],
        trust_forwarded_for: bool = False,
        fail_closed: bool = False,
    ) -> None:
        self.app = app
        self._protected = frozenset(
            (method.upper(), path) for method, path in protected
        )
        # KI-064: XFF — клиентский заголовок; доверяем только за прокси.
        self._trust_forwarded_for = trust_forwarded_for
        # KI-015: при недоступном Redis по умолчанию fail-open; флаг
        # включает fail-closed (503) для SLA-сценариев.
        self._fail_closed = fail_closed

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] != "http" or not self._protected:
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        if (method, path) not in self._protected:
            await self.app(scope, receive, send)
            return

        limiter = _limiter_from_scope(scope)
        if limiter is None:
            await self.app(scope, receive, send)
            return

        key = (
            f"ratelimit:{method}:{path}:"
            f"{_client_ip(scope, self._trust_forwarded_for)}"
        )
        try:
            result = await limiter.hit(key)
        except Exception as exc:
            logger.warning("rate_limit_unavailable", error=str(exc), path=path)
            if not self._fail_closed:
                await self.app(scope, receive, send)
                return
            response = JSONResponse(
                status_code=503,
                content={
                    "detail": "Rate limiting is temporarily unavailable",
                    "code": "rate_limit_unavailable",
                },
                headers={"Retry-After": "5"},
            )
            await response(scope, receive, send)
            return

        if not result.allowed:
            logger.info(
                "rate_limited",
                path=path,
                ip=_client_ip(scope, self._trust_forwarded_for),
            )
            response = JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests",
                    "code": "rate_limited",
                },
                headers={
                    "Retry-After": str(result.reset_after_s),
                    "X-RateLimit-Limit": str(result.limit),
                    "X-RateLimit-Remaining": "0",
                },
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)


def _limiter_from_scope(scope: Scope) -> RedisRateLimiter | None:
    """Достать лимитер из `app.state` (создаётся в lifespan)."""
    app = scope.get("app")
    state = getattr(app, "state", None)
    limiter = getattr(state, "rate_limiter", None)
    return limiter if isinstance(limiter, RedisRateLimiter) else None


def _client_ip(scope: Scope, trust_forwarded_for: bool = False) -> str:
    """IP клиента: XFF только при доверенном прокси, иначе адрес сокета."""
    if trust_forwarded_for:
        for name, value in scope.get("headers", []):
            if name == b"x-forwarded-for":
                forwarded = str(value.decode("latin-1")).split(",")[0].strip()
                if forwarded:
                    return forwarded
    client = scope.get("client")
    if client:
        return str(client[0])
    return "unknown"
