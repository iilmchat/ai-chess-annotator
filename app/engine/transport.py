"""Транспорты UCI для Stockfish: локальный процесс и TCP (KI-013).

`EngineService` не знает, как именно доставлены UCI-команды: он работает
с :class:`UciTransport`. Локальный транспорт запускает бинарник
(`STOCKFISH_PATH` → `PATH`), TCP-транспорт подключается к UCI-over-TCP
серверу (`STOCKFISH_HOST`/`STOCKFISH_PORT`, docker-профиль `engine`).

TCP-режим нужен для горизонтального масштабирования (SPEC §10) и пула
движков в Docker: контейнер `stockfish` поднимает `socat ... fork`, поэтому
каждое TCP-соединение получает собственный процесс Stockfish.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Final, Protocol, runtime_checkable

from app.errors import EngineError, EngineNotFoundError

__all__ = [
    "DEFAULT_TCP_PORT",
    "LocalUciTransport",
    "TcpUciTransport",
    "UciTransport",
]

#: Порт по умолчанию для UCI-over-TCP (docker-compose профиль `engine`).
DEFAULT_TCP_PORT: Final[int] = 5000
#: Сколько ждать TCP-подключение.
_TCP_CONNECT_S: Final[float] = 5.0
#: Сколько ждать завершения процесса/соединения при закрытии.
_SHUTDOWN_S: Final[float] = 2.0


@runtime_checkable
class UciTransport(Protocol):
    """Минимальный двунаправленный канал UCI-команд."""

    @property
    def is_open(self) -> bool:
        """Открыт ли канал (процесс жив / соединение не закрыто)."""
        ...

    async def open(self) -> None:
        """Установить соединение или запустить процесс."""
        ...

    async def close(self) -> None:
        """Закрыть канал (идемпотентно)."""
        ...

    async def send(self, command: str) -> None:
        """Отправить одну UCI-команду (без завершающего перевода строки)."""
        ...

    async def readline(self) -> str:
        """Прочитать одну строку ответа без завершающего перевода строки."""
        ...


class LocalUciTransport:
    """UCI через stdin/stdout локального процесса Stockfish."""

    def __init__(self, executable: Path) -> None:
        self._executable = executable
        self._process: asyncio.subprocess.Process | None = None

    @property
    def is_open(self) -> bool:
        return self._process is not None and self._process.returncode is None

    async def open(self) -> None:
        try:
            self._process = await asyncio.create_subprocess_exec(
                str(self._executable),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError as exc:
            self._process = None
            raise EngineNotFoundError(
                f"Не удалось запустить Stockfish ({self._executable}): {exc}"
            ) from exc

    async def close(self) -> None:
        process = self._process
        self._process = None
        if process is None:
            return
        try:
            if process.stdin is not None and not process.stdin.is_closing():
                process.stdin.write(b"quit\n")
                await process.stdin.drain()
        except (BrokenPipeError, ConnectionResetError, RuntimeError):
            pass
        try:
            await asyncio.wait_for(process.wait(), timeout=_SHUTDOWN_S)
        except TimeoutError:
            process.kill()
            await process.wait()

    async def send(self, command: str) -> None:
        process = self._require_process()
        if process.stdin is None:
            raise EngineError("stdin движка закрыт")
        try:
            process.stdin.write((command + "\n").encode("ascii"))
            await process.stdin.drain()
        except (BrokenPipeError, ConnectionResetError) as exc:
            raise EngineError(f"Движок разорвал соединение: {exc}") from exc

    async def readline(self) -> str:
        process = self._require_process()
        if process.stdout is None:
            raise EngineError("stdout движка закрыт")
        raw = await process.stdout.readline()
        if raw == b"":
            raise EngineError("Stockfish неожиданно завершился (EOF)")
        return raw.decode("utf-8", errors="replace").strip()

    def _require_process(self) -> asyncio.subprocess.Process:
        if self._process is None:
            raise EngineError("Движок не запущен")
        return self._process


class TcpUciTransport:
    """UCI-over-TCP: одно соединение — одна UCI-сессия (KI-013)."""

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_TCP_PORT,
        *,
        connect_timeout_s: float = _TCP_CONNECT_S,
    ) -> None:
        self._host = host
        self._port = port
        self._connect_timeout_s = connect_timeout_s
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None

    @property
    def endpoint(self) -> str:
        """``host:port`` для сообщений об ошибках."""
        return f"{self._host}:{self._port}"

    @property
    def is_open(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def open(self) -> None:
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self._host, self._port),
                timeout=self._connect_timeout_s,
            )
        except (OSError, TimeoutError) as exc:
            self._reader = None
            self._writer = None
            raise EngineNotFoundError(
                "Не удалось подключиться к Stockfish по TCP "
                f"({self.endpoint}): {exc}"
            ) from exc

    async def close(self) -> None:
        writer = self._writer
        self._reader = None
        self._writer = None
        if writer is None:
            return
        try:
            writer.write(b"quit\n")
            await writer.drain()
        except (BrokenPipeError, ConnectionResetError, RuntimeError):
            pass
        writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), timeout=_SHUTDOWN_S)
        except (TimeoutError, ConnectionResetError, OSError):
            pass

    async def send(self, command: str) -> None:
        writer = self._require_writer()
        try:
            writer.write((command + "\n").encode("ascii"))
            await writer.drain()
        except (BrokenPipeError, ConnectionResetError) as exc:
            raise EngineError(
                f"TCP-соединение с движком разорвано ({self.endpoint}): {exc}"
            ) from exc

    async def readline(self) -> str:
        reader = self._require_reader()
        raw = await reader.readline()
        if raw == b"":
            raise EngineError(
                f"Stockfish закрыл TCP-соединение ({self.endpoint})"
            )
        return raw.decode("utf-8", errors="replace").strip()

    def _require_writer(self) -> asyncio.StreamWriter:
        if self._writer is None or self._writer.is_closing():
            raise EngineError("TCP-соединение с движком не открыто")
        return self._writer

    def _require_reader(self) -> asyncio.StreamReader:
        if self._reader is None:
            raise EngineError("TCP-соединение с движком не открыто")
        return self._reader
