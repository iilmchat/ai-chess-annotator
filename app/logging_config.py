"""Structured JSON-логирование приложения (KI-069, RULES §3.1).

`Settings.log_level` ранее не применялся: structlog работал с дефолтным
цветным `ConsoleRenderer`. Здесь настраиваются и stdlib-root (для uvicorn и
библиотек), и structlog через `ProcessorFormatter`, поэтому `trace_id` из
`app.tracing` (contextvars) попадает в каждую JSON-строку.

Конфигурация идемпотентна: `create_app()` вызывается много раз в тестах,
повторный `addHandler` привёл бы к дублированию логов.
"""

from __future__ import annotations

import logging
import sys

import structlog

from app.config import Settings

__all__ = ["configure_logging"]

_configured = False


def configure_logging(settings: Settings) -> None:
    """Включить JSON-логи с уровнем из настроек (один раз за процесс)."""
    global _configured
    if _configured:
        return

    level = logging.getLevelNamesMapping().get(
        settings.log_level.strip().upper(), logging.INFO
    )
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso"),
        ],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(level)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=False,
    )
    _configured = True
