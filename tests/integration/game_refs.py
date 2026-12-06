"""Хелперы тестов: ссылки на партию в публичном API (KI-016).

`/v1/analyze` возвращает `games.public_id` (UUID), а тесты для очистки и
прямых SQL-проверок по-прежнему работают с внутренним `games.id`. Здесь —
единственное место, где UUID превращается в id.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.db.models import Game


async def _load(ref: str) -> Game | None:
    try:
        public_id = UUID(str(ref))
    except ValueError:
        public_id = None
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            if public_id is None:
                return await session.get(Game, int(ref))
            return await session.scalar(
                select(Game).where(Game.public_id == public_id)
            )
    finally:
        await engine.dispose()


def game_id_by_ref(ref: str) -> int:
    """Внутренний `games.id` по публичному UUID или legacy числовой ссылке."""
    game = asyncio.run(_load(ref))
    assert game is not None, f"партия {ref!r} не найдена"
    return game.id


def game_public_id(game_id: int) -> str:
    """Публичный UUID по внутреннему `games.id` (для сравнения ответов)."""
    async def _load_public() -> str:
        engine = create_async_engine(
            get_settings().database_url, poolclass=NullPool
        )
        try:
            async with engine.connect() as connection:
                value = await connection.scalar(
                    select(Game.public_id).where(Game.id == game_id)
                )
        finally:
            await engine.dispose()
        assert value is not None, f"партия id={game_id} не найдена"
        return str(value)

    return asyncio.run(_load_public())
