"""Тесты rate limiting (T-009).

Redis-клиент подменён фейком: проверяется арифметика окна, поведение
middleware (429, заголовки, fail-open) и то, что незащищённые пути не
считаются. Настоящий Redis в этих тестах не нужен.
"""

from __future__ import annotations

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.api.ratelimit import RateLimitMiddleware, RedisRateLimiter


class FakeRedis:
    """Минимальный Lua-скрипт лимитера с флагом «сломаться»."""

    def __init__(self, *, fail: bool = False) -> None:
        self.counters: dict[str, int] = {}
        self.ttls: dict[str, int] = {}
        self.eval_calls = 0
        self.fail = fail

    async def eval(
        self, _script: str, _numkeys: int, key: str, window: int
    ) -> list[int]:
        self.eval_calls += 1
        if self.fail:
            raise ConnectionError("redis недоступен")
        self.counters[key] = self.counters.get(key, 0) + 1
        ttl = self.ttls.get(key, -1)
        if ttl < 0:
            ttl = int(window)
            self.ttls[key] = ttl
        return [self.counters[key], ttl]


def _make_app(
    limiter: RedisRateLimiter | None,
    *,
    trust_forwarded_for: bool = False,
    fail_closed: bool = False,
) -> Starlette:
    async def analyze_endpoint(_request: object) -> JSONResponse:
        return JSONResponse({"ok": True})

    async def health_endpoint(_request: object) -> JSONResponse:
        return JSONResponse({"ok": True})

    app = Starlette(
        routes=[
            Route("/v1/analyze", analyze_endpoint, methods=["POST"]),
            Route("/v1/health", health_endpoint, methods=["GET"]),
        ]
    )
    app.state.rate_limiter = limiter
    app.add_middleware(
        RateLimitMiddleware,
        protected=[("POST", "/v1/analyze")],
        trust_forwarded_for=trust_forwarded_for,
        fail_closed=fail_closed,
    )
    return app


# --- лимитер --------------------------------------------------------------


async def test_limiter_counts_and_blocks_after_limit() -> None:
    redis = FakeRedis()
    limiter = RedisRateLimiter(redis, limit=2, window_s=60)  # type: ignore[arg-type]

    first = await limiter.hit("k")
    second = await limiter.hit("k")
    third = await limiter.hit("k")

    assert first.allowed is True
    assert first.remaining == 1
    assert second.allowed is True
    assert second.remaining == 0
    assert third.allowed is False
    assert third.reset_after_s == 60
    assert redis.ttls["k"] == 60


async def test_limiter_hit_is_a_single_atomic_call() -> None:
    """KI-015: INCR и TTL ставятся одним EVAL, отдельного EXPIRE нет."""
    redis = FakeRedis()
    limiter = RedisRateLimiter(redis, limit=5, window_s=30)  # type: ignore[arg-type]

    await limiter.hit("k")
    await limiter.hit("k")

    assert redis.eval_calls == 2
    assert redis.ttls["k"] == 30


async def test_limiter_repairs_key_without_ttl() -> None:
    """Ключ, оставшийся без TTL после старого сбоя, получает окно заново."""
    redis = FakeRedis()
    redis.counters["k"] = 7
    redis.ttls["k"] = -1
    limiter = RedisRateLimiter(redis, limit=7, window_s=60)  # type: ignore[arg-type]

    result = await limiter.hit("k")

    assert result.allowed is False
    assert result.reset_after_s == 60
    assert redis.ttls["k"] == 60


async def test_limiter_reports_remaining_ttl() -> None:
    redis = FakeRedis()
    redis.ttls["k"] = 42
    limiter = RedisRateLimiter(redis, limit=10, window_s=60)  # type: ignore[arg-type]

    result = await limiter.hit("k")

    assert result.reset_after_s == 42


def test_limiter_validates_arguments() -> None:
    redis = FakeRedis()
    for kwargs in ({"limit": 0, "window_s": 60}, {"limit": 1, "window_s": 0}):
        try:
            RedisRateLimiter(redis, **kwargs)  # type: ignore[arg-type]
        except ValueError:
            continue
        raise AssertionError(f"ожидался ValueError для {kwargs}")


# --- middleware -----------------------------------------------------------


def test_middleware_blocks_after_limit_with_headers() -> None:
    limiter = RedisRateLimiter(FakeRedis(), limit=2, window_s=60)  # type: ignore[arg-type]
    client = TestClient(_make_app(limiter))

    assert client.post("/v1/analyze", json={"pgn": "x"}).status_code == 200
    assert client.post("/v1/analyze", json={"pgn": "x"}).status_code == 200
    blocked = client.post("/v1/analyze", json={"pgn": "x"})

    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limited"
    assert blocked.headers["Retry-After"] == "60"
    assert blocked.headers["X-RateLimit-Limit"] == "2"
    assert blocked.headers["X-RateLimit-Remaining"] == "0"


def test_middleware_ignores_unprotected_paths() -> None:
    redis = FakeRedis()
    limiter = RedisRateLimiter(redis, limit=1, window_s=60)  # type: ignore[arg-type]
    client = TestClient(_make_app(limiter))

    for _ in range(5):
        assert client.get("/v1/health").status_code == 200

    assert redis.eval_calls == 0


def test_middleware_fails_open_when_redis_is_down() -> None:
    limiter = RedisRateLimiter(FakeRedis(fail=True), limit=1, window_s=60)  # type: ignore[arg-type]
    client = TestClient(_make_app(limiter))

    for _ in range(3):
        assert client.post("/v1/analyze", json={"pgn": "x"}).status_code == 200


def test_middleware_fails_closed_when_configured() -> None:
    """KI-015: с RATE_LIMIT_FAIL_CLOSED=true недоступный Redis даёт 503."""
    limiter = RedisRateLimiter(FakeRedis(fail=True), limit=1, window_s=60)  # type: ignore[arg-type]
    client = TestClient(_make_app(limiter, fail_closed=True))

    response = client.post("/v1/analyze", json={"pgn": "x"})

    assert response.status_code == 503
    assert response.json()["code"] == "rate_limit_unavailable"
    assert response.headers["Retry-After"] == "5"


def test_middleware_separates_clients_by_ip() -> None:
    limiter = RedisRateLimiter(FakeRedis(), limit=1, window_s=60)  # type: ignore[arg-type]
    client = TestClient(_make_app(limiter, trust_forwarded_for=True))

    first = client.post(
        "/v1/analyze", json={"pgn": "x"}, headers={"X-Forwarded-For": "10.0.0.1"}
    )
    second = client.post(
        "/v1/analyze", json={"pgn": "x"}, headers={"X-Forwarded-For": "10.0.0.2"}
    )
    third = client.post(
        "/v1/analyze", json={"pgn": "x"}, headers={"X-Forwarded-For": "10.0.0.1"}
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429


def test_middleware_passes_through_without_limiter() -> None:
    client = TestClient(_make_app(None))

    assert client.post("/v1/analyze", json={"pgn": "x"}).status_code == 200


def test_middleware_ignores_xff_by_default() -> None:
    """KI-064: без TRUST_FORWARDED_FOR подмена XFF не создаёт новый ключ."""
    redis = FakeRedis()
    limiter = RedisRateLimiter(redis, limit=1, window_s=60)  # type: ignore[arg-type]
    client = TestClient(_make_app(limiter))

    first = client.post(
        "/v1/analyze", json={"pgn": "x"}, headers={"X-Forwarded-For": "10.0.0.1"}
    )
    spoofed = client.post(
        "/v1/analyze", json={"pgn": "x"}, headers={"X-Forwarded-For": "10.0.0.2"}
    )

    assert first.status_code == 200
    assert spoofed.status_code == 429
    assert all("10.0.0." not in key for key in redis.counters)
