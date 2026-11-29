"""T-137: распределение бюджета времени анализа (чистая логика)."""

from __future__ import annotations

from app.engine.budget import MIN_DEPTH, MIN_MOVETIME_MS, plan_search_budget
from app.engine.service import ENGINE_PROFILES

CLUB = ENGINE_PROFILES["club"]


def test_zero_deadline_keeps_profile() -> None:
    budget = plan_search_budget(
        profile=CLUB,
        position_index=0,
        total_positions=100,
        deadline_ms=0,
        pool_size=4,
    )
    assert (budget.depth, budget.movetime_ms, budget.deadline_s) == (
        CLUB.depth,
        CLUB.movetime_ms,
        None,
    )


def test_budget_decreases_towards_end() -> None:
    plans = [
        plan_search_budget(
            profile=CLUB,
            position_index=i,
            total_positions=200,
            deadline_ms=20_000,
            pool_size=4,
            now=0.0,
        )
        for i in range(200)
    ]
    assert all(p.movetime_ms >= MIN_MOVETIME_MS for p in plans)
    assert all(p.depth >= MIN_DEPTH for p in plans)
    assert all(p.depth <= CLUB.depth for p in plans)
    # Поздние позиции получают не больше времени, чем ранние.
    assert plans[-1].movetime_ms <= plans[0].movetime_ms
    assert plans[-1].deadline_s is not None
    assert plans[0].deadline_s is not None
    assert plans[-1].deadline_s <= plans[0].deadline_s


def test_exhausted_budget_falls_back_to_minimum() -> None:
    budget = plan_search_budget(
        profile=CLUB,
        position_index=150,
        total_positions=200,
        deadline_ms=100,
        pool_size=1,
        elapsed_ms=1000,
        now=0.0,
    )
    assert budget.movetime_ms == MIN_MOVETIME_MS
    assert budget.depth == MIN_DEPTH
    assert budget.deadline_s is not None
