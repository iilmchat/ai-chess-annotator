"""T-136: регрессионный бенчмарк детектора мотивов (KI-019)."""

from __future__ import annotations

import json
from pathlib import Path

import chess

from app.motifs.benchmark import evaluate, load_cases

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "motif_benchmark.json"
MIN_CASES = 20
MIN_PRECISION = 0.80
MIN_RECALL = 0.80
MAX_FALSE_POSITIVES = 2


def _cases():
    return load_cases(FIXTURE)


def test_fixture_schema_and_frozen_ids() -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    cases = payload["cases"]
    assert len(cases) >= MIN_CASES
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        chess.Board(case["fen"])  # валидный FEN
        assert case["phase"] in {"opening", "middlegame", "endgame"}


def test_hanging_piece_precision_recall() -> None:
    metrics = evaluate(_cases()).by_type["hanging_piece"]
    assert metrics.precision >= MIN_PRECISION
    assert metrics.recall >= MIN_RECALL
    assert metrics.fp <= MAX_FALSE_POSITIVES


def test_fork_precision_recall() -> None:
    metrics = evaluate(_cases()).by_type["fork"]
    assert metrics.precision >= MIN_PRECISION
    assert metrics.recall >= MIN_RECALL
    assert metrics.fp <= MAX_FALSE_POSITIVES


def test_phase_breakdown_has_all_phases() -> None:
    report = evaluate(_cases())
    assert set(report.by_phase) == {"opening", "middlegame", "endgame"}
    assert all(report.by_phase.values())


def test_total_matches_fixture() -> None:
    report = evaluate(_cases())
    assert report.total == len(_cases())
