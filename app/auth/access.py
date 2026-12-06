"""Проверки доступа к партиям и комментариям (изоляция данных, KI-035).

Правило: владелец видит свои записи, администратор — все. Для чужих
записей отвечаем `404`, а не `403`, чтобы не раскрывать существование
чужих `games.id`.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AdminRole, Commentary, Game, User
from app.errors import NotFoundError

__all__ = [
    "GameRef",
    "ensure_commentary_access",
    "ensure_game_access",
    "get_accessible_commentary",
    "get_accessible_game",
    "normalize_game_ref",
]

#: Ссылка на партию из API: публичный UUID, его строка или legacy int id.
GameRef = int | str | UUID


def normalize_game_ref(value: int | str) -> int | str:
    """Проверить ссылку на партию из тела запроса (Pydantic-валидатор).

    Принимает положительный int, строку с числом или UUID. Возвращает
    int для числовых ссылок и строку UUID — дальше ``get_accessible_game``
    сам решает, как искать.
    """
    if isinstance(value, int):
        if value < 1:
            raise ValueError("analysis_id должен быть положительным")
        return value
    raw = str(value).strip()
    if not raw:
        raise ValueError("analysis_id не может быть пустым")
    if raw.isdigit():
        number = int(raw)
        if number < 1:
            raise ValueError("analysis_id должен быть положительным")
        return number
    try:
        UUID(raw)
    except ValueError as exc:
        raise ValueError("analysis_id должен быть UUID или числом") from exc
    return raw


def _is_admin(user: User) -> bool:
    return user.role == AdminRole.admin


def ensure_game_access(game: Game, user: User) -> None:
    """Проверить, что партия принадлежит пользователю или он администратор.

    Legacy-партии с `user_id IS NULL` доступны только администратору.

    Raises:
        NotFoundError: чужая/бесхозная партия (→ HTTP 404).
    """
    if _is_admin(user):
        return
    if game.user_id is None or game.user_id != user.id:
        raise NotFoundError(f"Партия {game.id} не найдена")


async def get_accessible_game(
    session: AsyncSession, game_ref: GameRef, user: User
) -> Game:
    """Загрузить партию по UUID/строке/legacy id и проверить доступ.

    Публичный контракт (KI-016) — UUID `games.public_id`; числовой `id`
    принимается для обратной совместимости со старыми ссылками.

    Raises:
        NotFoundError: партии нет или она чужая (→ HTTP 404).
    """
    game = await _load_game(session, game_ref)
    if game is None:
        raise NotFoundError(f"Партия {game_ref} не найдена")
    ensure_game_access(game, user)
    return game


async def _load_game(session: AsyncSession, game_ref: GameRef) -> Game | None:
    """Найти партию по UUID, UUID-строке или числовому id."""
    if isinstance(game_ref, int):
        return await session.get(Game, game_ref)

    raw = str(game_ref).strip()
    if not raw:
        return None
    if raw.isdigit():
        return await session.get(Game, int(raw))
    try:
        public_id = UUID(raw)
    except ValueError:
        return None
    return await session.scalar(select(Game).where(Game.public_id == public_id))


def ensure_commentary_access(
    commentary: Commentary, game: Game | None, user: User
) -> None:
    """Проверить доступ к комментарию через его партию.

    Raises:
        NotFoundError: партия недоступна (→ HTTP 404).
    """
    if game is None:
        raise NotFoundError(f"Комментарий {commentary.id} не найден")
    ensure_game_access(game, user)


async def get_accessible_commentary(
    session: AsyncSession, commentary_id: int, user: User
) -> Commentary:
    """Загрузить комментарий и проверить доступ к его партии."""
    commentary = await session.get(Commentary, commentary_id)
    if commentary is None:
        raise NotFoundError(f"Комментарий {commentary_id} не найден")
    game = await session.get(Game, commentary.game_id)
    ensure_commentary_access(commentary, game, user)
    return commentary
