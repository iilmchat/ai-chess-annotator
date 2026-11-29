"""Профиль пользователя: дневной расход токенов (T-037, T-028, KI-038, T-031b).

`subject`/`tier` берутся из общего резолвера `app.finops`: при валидном
access-токене это `user:{id}`, а тир читается из `users.tier` (T-083);
без токена — `ip:{ip}` и `free` (pro-белый список IP отменён). Поэтому
middleware и этот эндпоинт всегда считают один и тот же счётчик
`usage:{day}:{subject}` и одинаково понимают тариф.

Источники расхода (T-031b):

* быстрый путь — Redis-счётчик `TokenUsageTracker` (тот же, по которому
  middleware возвращает 429);
* fallback — durable-агрегат `usage_daily` за сегодня: используется, если
  Redis недоступен, счётчика нет (бюджет выключен) или ключ пуст;
* если доступны оба — `used = max(redis, db)`: durable-запись может
  отставать на время фонового upsert-а, максимум защищает от «отката»
  показателя вниз.

Схема ответа не менялась (frontend ждёт те же поля); ошибки БД и Redis
не ломают endpoint — в худшем случае отдаётся `_fallback` (как раньше).
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import append_audit
from app.auth.deps import get_current_user
from app.config import Settings, get_settings
from app.dataset.jobs import export_directory
from app.db.models import User
from app.db.session import get_session
from app.errors import ExportLinkInvalidError
from app.finops import (
    TierName,
    TokenBudgetStatus,
    next_utc_midnight,
    request_identity,
    usage_daily_tokens,
)
from app.gdpr import build_user_export, delete_user_data
from app.signed_exports import (
    EXPORT_LINK_SCOPE,
    sign_export_link,
    verify_export_link,
)

router = APIRouter(tags=["users"])


class UsageResponse(BaseModel):
    """Текущий дневной бюджет токенов."""

    tier: TierName
    used_tokens: int = Field(ge=0)
    limit_tokens: int = Field(ge=0)
    remaining_tokens: int = Field(ge=0)
    reset_at: int = Field(description="Epoch-секунды до сброса (UTC)")
    enabled: bool


def _limit_for_tier(cfg: Settings, tier: TierName) -> int:
    """Дневной лимит токенов для тира (из настроек)."""
    return (
        cfg.daily_token_limit_pro
        if tier == "pro"
        else cfg.daily_token_limit_free
    )


def _fallback(cfg: Settings, tier: TierName) -> UsageResponse:
    limit = _limit_for_tier(cfg, tier)
    return UsageResponse(
        tier=tier,
        used_tokens=0,
        limit_tokens=limit,
        remaining_tokens=limit,
        reset_at=0,
        enabled=False,
    )


@router.get("/users/me/usage", response_model=UsageResponse)
async def my_usage(request: Request) -> UsageResponse:
    """Вернуть тир, расход и лимит токенов за текущий день (UTC)."""
    cfg = getattr(request.app.state, "settings", None) or get_settings()
    # T-083: тот же резолвер, что у TokenBudgetMiddleware — subject из JWT,
    # tier из `users.tier` в БД.
    subject, resolved_tier = await request_identity(request, cfg)
    tier: TierName = cast("TierName", resolved_tier)

    # Быстрый путь: Redis (источник 429). Ошибка/отсутствие трекера — не
    # повод падать: ниже подстрахует durable-агрегат.
    status: TokenBudgetStatus | None = None
    tracker = getattr(request.app.state, "token_usage_tracker", None)
    if tracker is not None:
        try:
            status = await tracker.check(subject, tier)
        except Exception:
            status = None

    # Durable-fallback (T-031b): None — строки нет или БД недоступна.
    db_used = await usage_daily_tokens(subject)
    redis_used = status.used if status is not None else None
    used_values = [used for used in (redis_used, db_used) if used is not None]
    if not used_values:
        return _fallback(cfg, tier)

    used = max(used_values)
    limit = status.limit if status is not None else _limit_for_tier(cfg, tier)
    reset_at = (
        status.reset_at
        if status is not None
        else int(next_utc_midnight().timestamp())
    )
    return UsageResponse(
        tier=tier,
        used_tokens=used,
        limit_tokens=limit,
        remaining_tokens=max(0, limit - used),
        reset_at=reset_at,
        enabled=True,
    )


class DeleteAccountResponse(BaseModel):
    """Подтверждение GDPR-удаления (T-139)."""

    deleted: bool
    user_id: int
    deleted_at: datetime


class UserExportResponse(BaseModel):
    """Подписанная ссылка на архив данных пользователя (T-139)."""

    download_url: str
    expires_at: datetime
    scope: str
    rows: int = Field(ge=0)
    sha256: str


@router.delete("/users/me", response_model=DeleteAccountResponse)
async def delete_me(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DeleteAccountResponse:
    """GDPR: удалить аккаунт и все связанные данные.

    Владелец берётся только из JWT: ``user_id`` из пути/тела не принимается.
    Удаление и аудит — в одной транзакции (``delete_user_data`` коммитит).
    Верификация email не требуется: она не должна мешать забрать/удалить
    свои данные.
    """
    uid = int(user.id)
    await delete_user_data(session, user=user)
    return DeleteAccountResponse(
        deleted=True, user_id=uid, deleted_at=datetime.now(UTC)
    )


@router.get("/users/me/export", response_model=UserExportResponse)
async def export_me(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserExportResponse:
    """GDPR: собрать архив и вернуть подписанную ссылку с коротким TTL."""
    signed_at = time.time()
    path, meta = await build_user_export(session, user=user, settings=settings)
    download_url = sign_export_link(
        kind="gdpr", resource=path.name, settings=settings, now=signed_at
    )
    await append_audit(
        session,
        actor=f"user:{user.id}",
        action="user.export",
        target_id=str(user.id),
        details={
            "file": path.name,
            "rows": meta["total"],
            "sha256": meta["sha256"],
        },
    )
    await session.commit()
    return UserExportResponse(
        download_url=download_url,
        expires_at=datetime.fromtimestamp(
            signed_at + max(1, settings.export_link_ttl_min) * 60, UTC
        ),
        scope=EXPORT_LINK_SCOPE,
        rows=int(meta["total"]),
        sha256=str(meta["sha256"]),
    )


@router.get("/users/me/export/download")
async def download_user_export(
    token: Annotated[str, Query(min_length=1, description="Подписанная ссылка")],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> FileResponse:
    """Скачать GDPR-архив по подписанной ссылке — без Bearer/cookie.

    Ссылка несёт отдельный scope ``export:download`` и TTL; подмена имени
    файла, чужой scope или просрочка дают 401 ``export_link_invalid``.
    """
    claims = verify_export_link(token, settings=settings, expected_kind="gdpr")
    user_id = claims.user_id  # проверяет формат имени файла
    root = export_directory(settings)
    path = (root / claims.resource).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ExportLinkInvalidError("Файл экспорта не найден")

    await append_audit(
        session,
        actor="link:export",
        action="user.export.download",
        target_id=str(user_id),
        details={"file": claims.resource},
    )
    await session.commit()
    return FileResponse(
        path,
        media_type="application/zip",
        filename=f"user-data-{user_id}.zip",
        headers={"Cache-Control": "no-store"},
    )
