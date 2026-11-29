import shutil
from typing import Literal

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.session import get_session

router = APIRouter(tags=["health"])

ComponentStatus = Literal["ok", "error", "skipped"]


class ComponentHealth(BaseModel):
    status: ComponentStatus
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    components: dict[str, ComponentHealth]


async def _check_db(session: AsyncSession) -> ComponentHealth:
    try:
        await session.execute(text("SELECT 1"))
        return ComponentHealth(status="ok")
    except Exception as exc:
        return ComponentHealth(status="error", detail=str(exc))


async def _check_redis(settings: Settings) -> ComponentHealth:
    # redis-py 5.x поставляет py.typed, но `from_url` в нём остаётся без
    # аннотаций — это upstream-пробел, а не наш код (см. KI-004).
    client: aioredis.Redis = aioredis.from_url(  # type: ignore[no-untyped-call]
        settings.redis_url, socket_timeout=2
    )
    try:
        await client.ping()
        return ComponentHealth(status="ok")
    except Exception as exc:
        return ComponentHealth(status="error", detail=str(exc))
    finally:
        await client.aclose()


def _check_stockfish(settings: Settings) -> ComponentHealth:
    if settings.stockfish_host:
        return ComponentHealth(status="ok", detail="tcp-mode (not probed)")
    if shutil.which(settings.stockfish_path) or shutil.which("stockfish"):
        return ComponentHealth(status="ok")
    return ComponentHealth(status="error", detail="stockfish binary not found")


def _check_llm(settings: Settings) -> ComponentHealth:
    if settings.openai_api_key or settings.anthropic_api_key or settings.deepseek_api_key:
        return ComponentHealth(status="ok", detail="cloud key present")
    if settings.vllm_base_url:
        return ComponentHealth(status="skipped", detail="local vllm configured")
    return ComponentHealth(status="skipped")


@router.get("/health", response_model=HealthResponse)
async def health(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    components = {
        "db": await _check_db(session),
        "redis": await _check_redis(settings),
        "stockfish": _check_stockfish(settings),
        "llm": _check_llm(settings),
    }
    # Любой компонент не в статусе "ok" (error или skipped) — сервис
    # работоспособен, но неполон: healthcheck отдаёт "degraded".
    overall: Literal["ok", "degraded"] = (
        "ok" if all(c.status == "ok" for c in components.values()) else "degraded"
    )
    return HealthResponse(status=overall, components=components)


@router.get("/live", response_model=HealthResponse)
async def live() -> HealthResponse:
    """Liveness: процесс жив и отвечает — без проверки зависимостей (KI-066)."""
    return HealthResponse(status="ok", components={})


@router.get("/ready")
async def ready(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    """Readiness: БД/Redis/Stockfish готовы; LLM — опциональна.

    В отличие от ``/health`` (всегда 200, статус в теле), этот эндпоинт
    отдаёт 503 при неготовой зависимости — оркестратор снимает трафик.
    """
    components = {
        "db": await _check_db(session),
        "redis": await _check_redis(settings),
        "stockfish": _check_stockfish(settings),
    }
    failed = {
        name: component.model_dump()
        for name, component in components.items()
        if component.status != "ok"
    }
    if failed:
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Service is not ready",
                "code": "not_ready",
                "components": failed,
            },
        )
    return JSONResponse(status_code=200, content={"status": "ok"})