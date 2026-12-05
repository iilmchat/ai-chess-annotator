"""Транспорты UCI: TCP-режим (KI-013) и локальный процесс.

TCP-тесты не требуют настоящего Stockfish: локальный asyncio-сервер
эмулирует UCI-рукопожатие, `isready` и ответ на `go`.
"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from app.config import Settings
from app.engine.service import EngineService
from app.engine.transport import (
    DEFAULT_TCP_PORT,
    LocalUciTransport,
    TcpUciTransport,
)
from app.errors import EngineError, EngineNotFoundError
from app.ingestion.models import STARTING_FEN

_INFO_1 = (
    "info depth 1 seldepth 1 multipv 1 score cp 12 nodes 1 nps 1 "
    "time 1 pv e2e4"
)
_INFO_2 = (
    "info depth 1 seldepth 1 multipv 2 score cp 5 nodes 1 nps 1 "
    "time 1 pv d2d4"
)


async def _fake_uci_server(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter
) -> None:
    """Минимальный UCI-сервер: uci/isready/go/quit."""
    try:
        while True:
            raw = await reader.readline()
            if raw == b"":
                break
            command = raw.decode("ascii").strip()
            if command == "uci":
                writer.write(b"id name TestFish 1.0\nuciok\n")
                await writer.drain()
            elif command == "isready":
                writer.write(b"readyok\n")
                await writer.drain()
            elif command.startswith("go "):
                writer.write(f"{_INFO_1}\n{_INFO_2}\nbestmove e2e4\n".encode())
                await writer.drain()
            elif command == "quit":
                break
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except ConnectionError:
            pass


async def _start_server() -> tuple[asyncio.Server, int]:
    server = await asyncio.start_server(_fake_uci_server, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    assert isinstance(port, int)
    return server, port


@pytest.fixture()
async def tcp_server() -> AsyncIterator[int]:
    server, port = await _start_server()
    try:
        yield port
    finally:
        server.close()
        await server.wait_closed()


def _tcp_settings(port: int, *, missing_path: Path | None = None) -> Settings:
    path = missing_path or Path("missing-stockfish-does-not-exist")
    return Settings(
        stockfish_path=str(path),
        stockfish_host="127.0.0.1",
        stockfish_port=port,
    )


async def test_tcp_mode_analyzes_without_local_binary(tcp_server: int) -> None:
    """STOCKFISH_HOST включает TCP даже при отсутствующем локальном бинарнике."""
    service = EngineService(_tcp_settings(tcp_server))
    try:
        lines = await service.analyze(STARTING_FEN, "beginner")
    finally:
        await service.aclose()

    assert [line.move_uci for line in lines] == ["e2e4", "d2d4"]
    assert lines[0].multipv == 1
    assert lines[0].score_cp == 12
    assert lines[1].multipv == 2


async def test_tcp_mode_remembers_engine_name(tcp_server: int) -> None:
    service = EngineService(_tcp_settings(tcp_server))
    try:
        await service.analyze(STARTING_FEN, "beginner")
        # Приватное поле: проверяем именно UCI `id name` из рукопожатия.
        engine = service._engine
    finally:
        await service.aclose()

    assert engine is not None
    assert engine.name == "TestFish 1.0"


async def test_tcp_connection_refused_raises_not_found() -> None:
    # Свободный эфемерный порт: закрываем сокет и сразу подключаемся.
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    service = EngineService(_tcp_settings(port))
    try:
        with pytest.raises(EngineNotFoundError, match="по TCP"):
            await service.analyze(STARTING_FEN, "beginner")
    finally:
        await service.aclose()


async def test_tcp_eof_raises_engine_error() -> None:
    async def close_immediately(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.readline()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(close_immediately, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    assert isinstance(port, int)
    try:
        service = EngineService(_tcp_settings(port))
        try:
            with pytest.raises(EngineError, match="закрыл TCP"):
                await service.analyze(STARTING_FEN, "beginner")
        finally:
            await service.aclose()
    finally:
        server.close()
        await server.wait_closed()


async def test_transport_defaults_and_closed_state() -> None:
    transport = TcpUciTransport("127.0.0.1")
    assert transport.endpoint == f"127.0.0.1:{DEFAULT_TCP_PORT}"
    assert transport.is_open is False
    with pytest.raises(EngineError, match="не открыто"):
        await transport.send("uci")
    with pytest.raises(EngineError, match="не открыто"):
        await transport.readline()
    await transport.close()


async def test_local_transport_missing_binary_raises(tmp_path: Path) -> None:
    transport = LocalUciTransport(tmp_path / "missing-stockfish.exe")
    assert transport.is_open is False
    with pytest.raises(EngineNotFoundError, match="Не удалось запустить"):
        await transport.open()
    await transport.close()
