"""T-137/KI-017: 200+ полуходов укладываются в общий бюджет 30 с (SPEC §9)."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app

PGN = " ".join(
    f"{i}. Nf3 Nf6 {i+1}. Ng1 Ng8" for i in range(1, 101, 2)
).strip()


def test_bench() -> None:
    cfg = get_settings().model_copy(
        update={
            "app_env": "test",
            "test_auth_bypass": True,
            "rate_limit_enabled": False,
            "token_budget_enabled": False,
            "llm_warmup_enabled": False,
            "semantic_cache_enabled": False,
            "prompt_pubsub_enabled": False,
            "engine_cache_enabled": False,
        }
    )
    with TestClient(create_app(cfg)) as client:
        started = time.perf_counter()
        response = client.post(
            "/v1/analyze",
            json={"pgn": PGN, "level": "club", "deadline_ms": 30_000},
        )
        wall = int((time.perf_counter() - started) * 1000)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["moves_analyzed"] >= 200
    assert body["deadline_ms"] == 30_000
    assert body["budget_exceeded"] is False
    # DoD T-137: 200+ полуходов укладываются в SLA SPEC §9 (≤ 30 с).
    assert wall <= 30_000, f"analysis took {wall} ms"
