"""KI-069: structlog пишет JSON с уровнем из Settings."""

from __future__ import annotations

import json
import logging

import structlog

import app.logging_config as logging_config
from app.config import Settings


def test_configure_logging_emits_json(monkeypatch: object, capsys: object) -> None:
    saved = structlog.get_config()
    root = logging.getLogger()
    original_handlers = list(root.handlers)
    try:
        monkeypatch.setattr(logging_config, "_configured", False)  # type: ignore[attr-defined]
        cfg = Settings(_env_file=None, app_env="test", log_level="INFO")
        logging_config.configure_logging(cfg)
        structlog.get_logger("test.json").info("unit_event", answer=42)
        lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]  # type: ignore[attr-defined]
        assert lines, "лог не записан"
        record = json.loads(lines[-1])
        assert record["event"] == "unit_event"
        assert record["answer"] == 42
        assert record["level"] == "info"
    finally:
        structlog.configure(**saved)
        for handler in list(root.handlers):
            if handler not in original_handlers:
                root.removeHandler(handler)
