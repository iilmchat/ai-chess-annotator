"""GDPR: удаление аккаунта и экспорт данных пользователя (T-139, KI-062).

Факты из SPEC §5 / RULES §7.3: владелец может удалить аккаунт со всеми
связанными данными и получить архив своих данных. Здесь нет FastAPI —
только БД, файлы и аудит.

Важно: ``games.user_id`` и ``llm_calls.*`` объявлены с ``ON DELETE SET NULL``,
поэтому наивное ``DELETE FROM users`` оставит «бесхозные» строки. Удаление
явное и детерминированное, в одной транзакции; аудит пишется **до** удаления
пользователя (таблица append-only, триггер запрещает UPDATE/DELETE).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
import zipfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import delete, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import append_audit, hash_text
from app.config import Settings
from app.dataset.jobs import export_directory
from app.db.models import (
    Commentary,
    Edit,
    Game,
    LlmCall,
    Motif,
    Move,
    UsageDaily,
    User,
)

__all__ = [
    "DeletionCounts",
    "build_user_export",
    "delete_user_data",
]

#: Версия формата архива (изменение структуры — бамп).
ARCHIVE_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class DeletionCounts:
    """Сколько строк удалено — в аудит и отчёт, без PII."""

    games: int
    moves: int
    motifs: int
    commentaries: int
    edits: int
    llm_calls: int
    usage_daily: int

    @property
    def total(self) -> int:
        """Сумма удалённых строк."""
        return (
            self.games
            + self.moves
            + self.motifs
            + self.commentaries
            + self.edits
            + self.llm_calls
            + self.usage_daily
        )


def _dump(rows: list[Any]) -> str:
    """JSONL-строка на запись; даты/Decimal/UUID приводятся к str."""
    return "".join(
        json.dumps(row, ensure_ascii=False, default=str) + "\n" for row in rows
    )


def _profile(user: User) -> dict[str, Any]:
    """Профиль без пароля и служебных хешей."""
    return {
        "id": user.id,
        "email": user.email,
        "level": str(user.level),
        "role": str(user.role),
        "tier": user.tier,
        "is_active": user.is_active,
        "is_verified": user.is_verified,
        "display_name": user.display_name,
        "created_at": user.created_at,
    }


async def _rows(session: AsyncSession, model: Any, condition: Any) -> list[dict[str, Any]]:
    """Выбрать строки и превратить в списки словарей для JSONL."""
    result = await session.scalars(select(model).where(condition))
    return [
        {column.name: getattr(row, column.name) for column in model.__table__.columns}
        for row in result.all()
    ]


async def delete_user_data(
    session: AsyncSession,
    *,
    user: User,
) -> DeletionCounts:
    """Удалить аккаунт и все связанные данные в одной транзакции.

    Порядок: llm_calls → edits → commentaries(свои и на своих партиях) →
    games (CASCADE: moves → motifs, commentaries → edits) → usage_daily →
    аудит → users. ``session.commit()`` делает эта функция.
    """
    uid = int(user.id)
    game_ids = list(
        (await session.scalars(select(Game.id).where(Game.user_id == uid))).all()
    )
    commentary_condition = (
        or_(Commentary.user_id == uid, Commentary.game_id.in_(game_ids))
        if game_ids
        else Commentary.user_id == uid
    )
    commentary_ids = list(
        (
            await session.scalars(select(Commentary.id).where(commentary_condition))
        ).all()
    )
    edit_condition = or_(
        Edit.user_id == uid,
        Edit.editor_id == uid,
        Edit.commentary_id.in_(commentary_ids) if commentary_ids else false(),
    )
    llm_condition = or_(
        LlmCall.actor_id == uid,
        LlmCall.game_id.in_(game_ids) if game_ids else false(),
        LlmCall.commentary_id.in_(commentary_ids) if commentary_ids else false(),
    )
    move_condition = Move.game_id.in_(game_ids) if game_ids else false()

    async def count(model: Any, condition: Any) -> int:
        value = await session.scalar(select(func.count()).select_from(model).where(condition))
        return int(value or 0)

    counts = DeletionCounts(
        games=await count(Game, Game.user_id == uid),
        moves=await count(Move, move_condition),
        motifs=await count(
            Motif,
            Motif.move_id.in_(select(Move.id).where(move_condition)),
        ),
        commentaries=await count(Commentary, commentary_condition),
        edits=await count(Edit, edit_condition),
        llm_calls=await count(LlmCall, llm_condition),
        usage_daily=await count(
            UsageDaily,
            and_usage_daily(uid),
        ),
    )

    await session.execute(delete(LlmCall).where(llm_condition))
    await session.execute(delete(Edit).where(edit_condition))
    await session.execute(delete(Commentary).where(commentary_condition))
    await session.execute(delete(Game).where(Game.user_id == uid))
    await session.execute(delete(UsageDaily).where(and_usage_daily(uid)))

    await append_audit(
        session,
        actor=f"user:{uid}",
        action="user.delete",
        target_id=str(uid),
        details={
            "counts": asdict(counts),
            "email_sha256": hash_text(user.email),
        },
    )
    await session.execute(delete(User).where(User.id == uid))
    await session.commit()
    return counts


def and_usage_daily(uid: int) -> Any:
    """Условие выбора durable-агрегатов пользователя (FK у таблицы нет)."""
    return (UsageDaily.subject_type == "user") & (UsageDaily.subject_key == str(uid))


def _write_archive(path: Path, files: dict[str, str]) -> None:
    """Записать ZIP (блокирующее I/O — вызывается через asyncio.to_thread)."""
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content.encode("utf-8"))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


async def build_user_export(
    session: AsyncSession,
    *,
    user: User,
    settings: Settings,
) -> tuple[Path, dict[str, Any]]:
    """Собрать ZIP-архив данных пользователя в ``EXPORT_DIR``.

    Returns:
        Путь к архиву и метаданные (``rows``, ``sha256``, ``created_at``).
    """
    uid = int(user.id)
    game_ids = list(
        (await session.scalars(select(Game.id).where(Game.user_id == uid))).all()
    )
    commentary_condition = (
        or_(Commentary.user_id == uid, Commentary.game_id.in_(game_ids))
        if game_ids
        else Commentary.user_id == uid
    )
    commentary_ids = list(
        (
            await session.scalars(select(Commentary.id).where(commentary_condition))
        ).all()
    )
    move_rows = await _rows(
        session,
        Move,
        Move.game_id.in_(game_ids) if game_ids else false(),
    )
    move_ids = [row["id"] for row in move_rows]
    edit_condition = or_(
        Edit.user_id == uid,
        Edit.editor_id == uid,
        Edit.commentary_id.in_(commentary_ids) if commentary_ids else false(),
    )
    llm_condition = or_(
        LlmCall.actor_id == uid,
        LlmCall.game_id.in_(game_ids) if game_ids else false(),
        LlmCall.commentary_id.in_(commentary_ids) if commentary_ids else false(),
    )

    files: dict[str, list[dict[str, Any]]] = {
        "games.jsonl": await _rows(session, Game, Game.user_id == uid),
        "moves.jsonl": move_rows,
        "motifs.jsonl": await _rows(
            session,
            Motif,
            Motif.move_id.in_(move_ids) if move_ids else false(),
        ),
        "commentaries.jsonl": await _rows(session, Commentary, commentary_condition),
        "edits.jsonl": await _rows(session, Edit, edit_condition),
        "llm_calls.jsonl": await _rows(session, LlmCall, llm_condition),
        "usage_daily.jsonl": await _rows(session, UsageDaily, and_usage_daily(uid)),
    }
    rows = {name.removesuffix(".jsonl"): len(values) for name, values in files.items()}
    created_at = datetime.now(UTC)
    manifest = {
        "schema_version": ARCHIVE_SCHEMA_VERSION,
        "user_id": uid,
        "created_at": created_at.isoformat(),
        "rows": rows,
        "note": "audit_logs is append-only and is not included",
    }
    contents: dict[str, str] = {
        "profile.json": json.dumps(_profile(user), ensure_ascii=False, default=str),
        **{name: _dump(values) for name, values in files.items()},
        "manifest.json": json.dumps(manifest, ensure_ascii=False),
    }
    path = export_directory(settings) / f"gdpr-{uid}-{uuid.uuid4().hex}.zip"
    await asyncio.to_thread(_write_archive, path, contents)
    sha256 = await asyncio.to_thread(_sha256_file, path)
    return path, {
        "rows": rows,
        "total": sum(rows.values()),
        "sha256": sha256,
        "created_at": created_at,
        "manifest": manifest,
    }
