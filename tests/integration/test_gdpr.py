"""GDPR-эндпоинты T-139: удаление, экспорт, подписанные ссылки (KI-062/KI-057).

Интеграционные тесты на реальном PostgreSQL: изоляция по владельцу,
аудит в той же транзакции, TTL/scope подписи и скачивание без JWT.
"""

from __future__ import annotations

import asyncio
import io
import json
import time
import uuid
import zipfile
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from itsdangerous import URLSafeSerializer
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.auth.tokens import create_access_token
from app.config import Settings, get_settings
from app.db.models import (
    AdminRole,
    AuditLog,
    Commentary,
    Edit,
    ExportJob,
    Game,
    Level,
    LlmCall,
    Motif,
    Move,
    UsageDaily,
    User,
)
from app.gdpr import delete_user_data
from app.main import create_app
from app.signed_exports import EXPORT_LINK_SCOPE, sign_export_link

PGN_A = "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 GDPR_ALPHA_UNIQUE"
PGN_B = "1. d4 d5 2. c4 e6 GDPR_BETA_UNIQUE"


def _db_available() -> bool:
    async def ping() -> None:
        engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        finally:
            await engine.dispose()

    try:
        asyncio.run(ping())
    except Exception:
        return False
    return True


pytestmark = pytest.mark.skipif(not _db_available(), reason="PostgreSQL недоступен")


@pytest.fixture()
def env(tmp_path: Path) -> Any:
    # Каждый тест — изолированный пользователь/БД (RULES §4.4).
    tmp = tmp_path
    settings = Settings(
        _env_file=None,
        app_env="test",
        test_auth_bypass=False,
        rate_limit_enabled=False,
        token_budget_enabled=False,
        llm_warmup_enabled=False,
        prompt_pubsub_enabled=False,
        semantic_cache_enabled=False,
        # `_env_file=None` не читает .env: переносим параметры БД явно,
        # иначе тест уйдёт на канонический порт 5434 (KI-002).
        postgres_host=get_settings().postgres_host,
        postgres_port=get_settings().postgres_port,
        postgres_db=get_settings().postgres_db,
        postgres_user=get_settings().postgres_user,
        postgres_password=get_settings().postgres_password,
        stockfish_path=get_settings().stockfish_path,
        jwt_secret="gdpr-integration-secret-0123456789-0123456789",
        export_dir=str(tmp / "exports"),
        export_link_ttl_min=1,
    )
    suffix = uuid.uuid4().hex
    email_a = f"gdpr-a-{suffix}@example.test"
    email_b = f"gdpr-b-{suffix}@example.test"
    email_admin = f"gdpr-admin-{suffix}@example.test"
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        engine, expire_on_commit=False
    )
    client = TestClient(create_app(settings), follow_redirects=False)
    client.__enter__()  # поднимаем portal для client.portal.call

    async def seed() -> tuple[dict[str, int], dict[str, str]]:
        async with factory() as session:
            users = [
                User(email=email_a, is_verified=True),
                User(email=email_b, is_verified=True),
                User(email=email_admin, role=AdminRole.admin, is_verified=True),
            ]
            session.add_all(users)
            await session.flush()
            ids = {
                name: int(user.id)
                for name, user in zip(("a", "b", "admin"), users, strict=True)
            }

            for name, pgn in (("a", PGN_A), ("b", PGN_B)):
                game = Game(pgn=pgn, user_id=ids[name])
                session.add(game)
                await session.flush()
                move = Move(
                    game_id=game.id,
                    ply=1,
                    san="e4",
                    fen="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
                )
                session.add(move)
                await session.flush()
                session.add(
                    Motif(move_id=move.id, type="fork", description="GDPR seed")
                )
                commentary = Commentary(
                    game_id=game.id,
                    user_id=ids[name],
                    level=Level.club,
                    text=f"commentary {name}",
                    model="test",
                )
                session.add(commentary)
                await session.flush()
                session.add(
                    Edit(
                        commentary_id=commentary.id,
                        user_id=ids[name],
                        editor_id=ids[name],
                        original_text="before",
                        edited_text="after",
                    )
                )
            session.add(
                LlmCall(
                    trace_id=uuid.uuid4(),
                    span_id=uuid.uuid4().hex[:16],
                    actor_id=ids["a"],
                    operation="commentary",
                    provider="local",
                    model="test",
                    latency_ms=1,
                    status="ok",
                )
            )
            session.add(
                UsageDaily(
                    subject_type="user",
                    subject_key=str(ids["a"]),
                    day=date.today(),
                    tokens_in=10,
                )
            )
            await session.commit()
            tokens = {
                name: create_access_token(user, settings)
                for name, user in zip(("a", "b", "admin"), users, strict=True)
            }
            return ids, tokens

    async def cleanup(ids: dict[str, int]) -> None:
        async with factory() as session:
            for uid in ids.values():
                user = await session.get(User, uid)
                if user is not None:
                    await delete_user_data(session, user=user)
            rows = (
                await session.scalars(
                    select(ExportJob).where(ExportJob.actor == f"jwt:{email_admin}")
                )
            ).all()
            for job in rows:
                path = Path(job.file_path or "")
                if await asyncio.to_thread(path.is_file):
                    await asyncio.to_thread(path.unlink)
                await session.delete(job)
            await session.commit()
        await engine.dispose()

    ids, tokens = client.portal.call(seed)
    try:
        yield client, settings, ids, tokens, factory, tmp
    finally:
        client.portal.call(cleanup, ids)
        client.__exit__(None, None, None)


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_delete_me_requires_jwt(env: Any) -> None:
    client, *_ = env
    response = client.delete("/v1/users/me")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


def test_delete_me_removes_all_data_and_writes_audit(env: Any) -> None:
    client, _settings, ids, tokens, factory, _ = env
    response = client.delete("/v1/users/me", headers=_headers(tokens["a"]))
    assert response.status_code == 200, response.text
    assert response.json()["deleted"] is True

    async def verify() -> dict[str, int]:
        async with factory() as session:
            async def count(model: Any, condition: Any) -> int:
                return int(
                    await session.scalar(
                        select(func.count()).select_from(model).where(condition)
                    )
                    or 0
                )

            audit = (
                await session.scalars(
                    select(AuditLog).where(
                        AuditLog.action == "user.delete",
                        AuditLog.target_id == str(ids["a"]),
                    )
                )
            ).first()
            return {
                "user": await count(User, User.id == ids["a"]),
                "game": await count(Game, Game.user_id == ids["a"]),
                "llm": await count(LlmCall, LlmCall.actor_id == ids["a"]),
                "usage": await count(
                    UsageDaily, UsageDaily.subject_key == str(ids["a"])
                ),
                "foreign": await count(Game, Game.user_id == ids["b"]),
                "audit": 0 if audit is None else 1,
            }

    counts = client.portal.call(verify)
    assert counts == {
        "user": 0,
        "game": 0,
        "llm": 0,
        "usage": 0,
        "foreign": 1,
        "audit": 1,
    }
    assert client.get("/auth/me", headers=_headers(tokens["a"])).status_code == 401


def test_export_me_signed_url_and_archive_isolation(env: Any) -> None:
    client, _settings, ids, tokens, _, _ = env
    response = client.get("/v1/users/me/export", headers=_headers(tokens["a"]))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["download_url"].startswith("/v1/users/me/export/download?token=")
    assert body["scope"] == EXPORT_LINK_SCOPE
    assert body["rows"] > 0

    download = client.get(body["download_url"])
    assert download.status_code == 200, download.text
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        names = archive.namelist()
        assert {"profile.json", "manifest.json", "games.jsonl"} <= set(names)
        games = archive.read("games.jsonl").decode("utf-8")
        manifest = json.loads(archive.read("manifest.json"))
    assert PGN_A in games
    assert PGN_B not in games
    assert manifest["user_id"] == ids["a"]


def test_export_link_expired_or_foreign_scope_rejected(env: Any) -> None:
    client, settings, ids, _tokens, _, _ = env
    expired = sign_export_link(
        kind="gdpr", resource=f"gdpr-{ids['a']}-{'0' * 32}.zip",
        settings=settings, now=time.time() - 3600,
    )
    assert client.get(expired).status_code == 401

    foreign_scope = URLSafeSerializer(
        settings.jwt_secret, salt="export-link-v1"
    ).dumps(
        {
            "v": 1,
            "scope": "admin-session",
            "kind": "gdpr",
            "resource": f"gdpr-{ids['a']}-{'0' * 32}.zip",
            "iat": int(time.time()),
        }
    )
    response = client.get(
        f"/v1/users/me/export/download?token={foreign_scope}"
    )
    assert response.status_code == 401
    assert response.json()["code"] == "export_link_invalid"


def test_dataset_download_accepts_signed_url(env: Any) -> None:
    client, _settings, ids, tokens, factory, tmp = env
    export_dir = tmp / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    path = export_dir / f"edits-gdpr-{ids['admin']}.jsonl"
    path.write_text('{"schema_version": 2}\n', encoding="utf-8")

    async def seed_job() -> int:
        async with factory() as session:
            job = ExportJob(
                status="done",
                actor=f"jwt:{ids['admin']}",
                filters={},
                file_path=str(path),
                file_size=path.stat().st_size,
                sha256="0" * 64,
                rows_exported=1,
            )
            session.add(job)
            await session.commit()
            return int(job.id)

    job_id = client.portal.call(seed_job)
    listing = client.get(
        f"/v1/admin/exports/jobs/{job_id}", headers=_headers(tokens["admin"])
    )
    assert listing.status_code == 200, listing.text
    url = listing.json()["download_url"]
    assert url.startswith(f"/v1/admin/exports/jobs/{job_id}/download?token=")
    download = client.get(url)
    assert download.status_code == 200, download.text
    assert '"schema_version": 2' in download.text
