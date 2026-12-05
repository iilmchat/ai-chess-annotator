"""FastAPI-зависимости аутентификации: пользователь из JWT.

Схема — `Authorization: Bearer <access-token>`. Refresh-токен здесь не
принимается: зависимости требуют claim ``type == "access"``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import TokenPayload, decode_token
from app.config import Settings, get_settings
from app.db.models import AdminRole, User
from app.db.session import get_session
from app.errors import AuthError, EmailNotVerifiedError, ForbiddenError

__all__ = [
    "get_current_user",
    "get_current_user_optional",
    "get_current_verified_user",
    "require_admin",
]

#: auto_error=False: сами решаем, что вернуть (401 с нашим `code`).
_bearer = HTTPBearer(auto_error=False, description="JWT access token")


async def _load_user(
    token: str, session: AsyncSession, settings: Settings
) -> User:
    """Проверить access-токен и загрузить активного пользователя."""
    payload: TokenPayload = decode_token(token, settings, expected_type="access")
    user = await session.get(User, payload.user_id)
    if user is None or not user.is_active:
        raise AuthError("Пользователь не найден или отключён")
    return user


async def get_current_user(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_bearer)
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    """Обязательная авторизация: валидный access-token активного пользователя.

    KI-064: проверенная идентичность кладётся в ``request.state.user`` —
    аудит берёт актора оттуда, а не из подделываемого заголовка.

    Raises:
        AuthError: заголовка нет, токен битый/просрочен/не того типа или
            пользователь отключён (→ HTTP 401).
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError("Требуется авторизация: заголовок Authorization: Bearer")
    user = await _load_user(credentials.credentials, session, settings)
    request.state.user = user
    return user


async def get_current_user_optional(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_bearer)
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User | None:
    """Мягкая авторизация: `None`, если токена нет или он невалиден.

    Для эндпоинтов, которые работают и анонимно (например, лимиты usage по
    IP), но при наличии валидного токена используют данные пользователя.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        user = await _load_user(credentials.credentials, session, settings)
    except AuthError:
        return None
    request.state.user = user
    return user


async def require_admin(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Только роль `admin` (для админских действий публичного API).

    Raises:
        ForbiddenError: аутентифицирован, но роль не admin (→ HTTP 403).
    """
    if user.role != AdminRole.admin:
        raise ForbiddenError("Требуются права администратора")
    return user


async def get_current_verified_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Пользователь с подтверждённым email (KI-041).

    Генерация (`/v1/analyze`, `/v1/commentary`) закрыта для
    ``is_verified=False``. ``admin``/``auditor`` пропускаются: это
    служебные учётки, которые создаются админом/скриптом, а не
    саморегистрацией. ``None`` (тестовый seam до flush) трактуется как
    «не False» — реальная колонка NOT NULL, так что это только тесты.

    Raises:
        EmailNotVerifiedError: email не подтверждён (→ HTTP 403,
            код `email_not_verified`).
    """
    if user.role in {AdminRole.admin, AdminRole.auditor}:
        return user
    if getattr(user, "is_verified", None) is False:
        raise EmailNotVerifiedError(
            "Подтвердите email, чтобы пользоваться анализом и комментариями"
        )
    return user
