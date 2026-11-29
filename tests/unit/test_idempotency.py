"""KI-068: повтор дорогого POST с Idempotency-Key не пересчитывает ответ."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.api.idempotency import IdempotencyMiddleware
from app.config import Settings


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.ex: dict[str, int | None] = {}

    async def set(
        self, key: str, value: str, *, nx: bool = False, ex: int | None = None
    ) -> bool | None:
        if nx and key in self.store:
            return None
        self.store[key] = value
        self.ex[key] = ex
        return True

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def delete(self, key: str) -> None:
        self.store.pop(key, None)
        self.ex.pop(key, None)


def _settings() -> Settings:
    return Settings(_env_file=None, app_env="test", jwt_secret="idem-test-secret-0123456789")


def _app() -> tuple[TestClient, FakeRedis, dict[str, int]]:
    counter = {"calls": 0}

    async def endpoint(request: Request) -> JSONResponse:
        counter["calls"] += 1
        return JSONResponse({"calls": counter["calls"]})

    app = Starlette(routes=[Route("/v1/analyze", endpoint, methods=["POST"])])
    redis = FakeRedis()
    settings = _settings()
    app.state.redis = redis
    app.state.settings = settings
    app.add_middleware(
        IdempotencyMiddleware,
        protected=[("POST", "/v1/analyze")],
        settings=settings,
    )
    return TestClient(app), redis, counter


def test_repeated_key_replays_response() -> None:
    client, redis, counter = _app()
    headers = {"Idempotency-Key": "client-op-1"}
    first = client.post("/v1/analyze", json={"pgn": "1. e4"}, headers=headers)
    second = client.post("/v1/analyze", json={"pgn": "1. e4"}, headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == {"calls": 1}
    assert second.headers["idempotent-replayed"] == "true"
    assert counter["calls"] == 1
    stored = [value for key, value in redis.store.items() if ":lock" not in key]
    assert len(stored) == 1
    assert redis.ex[next(key for key in redis.store if ":lock" not in key)] == 86400


def test_different_key_and_missing_header_are_not_replayed() -> None:
    client, _redis, counter = _app()
    client.post("/v1/analyze", json={}, headers={"Idempotency-Key": "a"})
    client.post("/v1/analyze", json={}, headers={"Idempotency-Key": "b"})
    client.post("/v1/analyze", json={})
    assert counter["calls"] == 3


def test_redis_failure_is_fail_open() -> None:
    client, redis, counter = _app()

    async def broken_set(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("redis down")

    redis.set = broken_set  # type: ignore[assignment]
    response = client.post(
        "/v1/analyze", json={}, headers={"Idempotency-Key": "op"}
    )
    assert response.status_code == 200
    assert counter["calls"] == 1
