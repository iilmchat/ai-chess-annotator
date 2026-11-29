"""Идемпотентность дорогих POST-запросов (KI-068).

Повтор `POST /analyze`, `/commentary`, `/chat` с тем же `Idempotency-Key` дол-
жен вернуть **тот же результат**, не запуская Stockfish/LLM повторно и не
списывая токены дважды. Ключ привязан кsubject'у (user:<id> или ip:<ip>) и
пути; заголовок в Redis не попадает — только его SHA256.

Ошибки Redis — fail-open (как rate limiting): доступность API важнее кэша.
SSE-маршруты сознательно не защищены: stream нельзя буферизовать.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from collections.abc import Iterable
from typing import Any

import structlog
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Settings, get_settings
from app.finops import request_subject

__all__ = ["IdempotencyMiddleware"]

logger = structlog.get_logger(__name__)

_DROP_HEADERS = frozenset(
    {
        "content-length",
        "transfer-encoding",
        "content-encoding",
        "date",
        "server",
        "x-trace-id",
        "idempotent-replayed",
    }
)


class IdempotencyMiddleware:
    """ASGI-middleware: reply-from-cache для PROTECTED `(method, path)`."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        protected: Iterable[tuple[str, str]],
        ttl_s: int = 24 * 3600,
        settings: Settings | None = None,
    ) -> None:
        self.app = app
        self._protected = frozenset(
            (method.upper(), path) for method, path in protected
        )
        self._ttl_s = max(1, ttl_s)
        self._settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._protected:
            await self.app(scope, receive, send)
            return
        method = scope.get("method", "")
        path = scope.get("path", "")
        if (method, path) not in self._protected:
            await self.app(scope, receive, send)
            return

        key = _header(scope, b"idempotency-key")
        if key is None or not 1 <= len(key) <= 255:
            await self.app(scope, receive, send)
            return

        app = scope.get("app")
        state = getattr(app, "state", None)
        redis = getattr(state, "redis", None)
        if redis is None:
            await self.app(scope, receive, send)
            return
        settings = self._settings or getattr(state, "settings", None) or get_settings()
        try:
            subject = request_subject(Request(scope), settings)
        except Exception:
            subject = "ip:unknown"
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        base = f"idempotency:{subject}:{method}:{path}:{digest}"
        lock = f"{base}:lock"

        try:
            # Быстрый путь: результат уже есть (обычный повтор после успеха).
            cached = await redis.get(base)
            if cached:
                await _replay(cached, scope, receive, send)
                return
            acquired = await redis.set(lock, "1", nx=True, ex=60)
        except Exception as exc:
            logger.warning("idempotency_redis_unavailable", error=str(exc))
            await self.app(scope, receive, send)
            return

        if not acquired:
            # Другой запрос ещё считает: короткий polling, затем 409.
            for _ in range(30):
                stored = await redis.get(base)
                if stored:
                    await _replay(stored, scope, receive, send)
                    return
                await asyncio.sleep(0.1)
            response = JSONResponse(
                status_code=409,
                content={
                    "detail": "Идентичный запрос уже обрабатывается",
                    "code": "idempotency_in_progress",
                },
            )
            await response(scope, receive, send)
            return

        try:
            start: Message | None = None
            body = bytearray()

            async def capture(message: Message) -> None:
                nonlocal start
                if message["type"] == "http.response.start":
                    start = dict(message)
                elif message["type"] == "http.response.body":
                    body.extend(message.get("body", b""))
                await send(message)

            await self.app(scope, receive, capture)
            if start is not None and 200 <= int(start["status"]) < 300:
                headers = {
                    name.decode("latin-1"): value.decode("latin-1")
                    for name, value in start.get("headers", [])
                    if name.decode("latin-1").lower() not in _DROP_HEADERS
                }
                payload = json.dumps(
                    {
                        "status": int(start["status"]),
                        "headers": headers,
                        "body": base64.b64encode(bytes(body)).decode("ascii"),
                    }
                )
                await redis.set(base, payload, ex=self._ttl_s)
                logger.info(
                    "idempotency_stored", path=path, subject=subject, size=len(body)
                )
        finally:
            try:
                await redis.delete(lock)
            except Exception as exc:
                logger.warning("idempotency_lock_release_failed", error=str(exc))


def _header(scope: Scope, name: bytes) -> str | None:
    for raw_name, raw_value in scope.get("headers", []):
        if raw_name.lower() == name:
            return str(raw_value.decode("latin-1"))
    return None


async def _replay(
    stored: Any, scope: Scope, receive: Receive, send: Send
) -> None:
    """Вернуть сохранённый ответ без пересчёта и повторного списания."""
    if isinstance(stored, bytes):
        stored = stored.decode("utf-8")
    payload = json.loads(stored)
    headers: dict[str, str] = dict(payload.get("headers", {}))
    headers["Idempotent-Replayed"] = "true"
    response = Response(
        content=base64.b64decode(payload["body"]),
        status_code=int(payload["status"]),
        headers=headers,
        media_type=headers.pop("content-type", None),
    )
    await response(scope, receive, send)
