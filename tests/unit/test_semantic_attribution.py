"""T-135: семантическая атрибуция мотивов и лучшего хода (KI-023)."""

from __future__ import annotations

import chess

from app.commentary.semantic import (
    extract_attribution_claims,
    strip_invalid_claims,
    validate_semantic_claims,
)
from app.engine.models import EngineLine, MoveAnalysis
from app.motifs.models import Motif

START = chess.STARTING_FEN


def _analysis(
    ply: int,
    *,
    best_san: str = "e4",
    best_uci: str = "e2e4",
    motifs: list[str] | None = None,
    lines: list[EngineLine] | None = None,
    best_known: bool = True,
) -> MoveAnalysis:
    return MoveAnalysis(
        ply=ply,
        played_move_san=best_san,
        played_move_uci=best_uci,
        eval_before=20,
        eval_after=10,
        best_move_uci=best_uci,
        best_move_san=best_san,
        best_move_known=best_known,
        delta_cp=0,
        classification="good",
        lines=lines or [],
        motifs=[
            Motif(type=motif, description="test", importance=3)
            for motif in (motifs or [])
        ],
    )


def _standard_analyses() -> list[MoveAnalysis]:
    # 21-й полуход — 11-й ход белых; 24-й — 12-й ход чёрных.
    return [_analysis(ply, best_san="Nf3", best_uci="g1f3") for ply in (21, 24)]


def test_extract_ru_motif_on_move_number() -> None:
    claims = extract_attribution_claims("На 12-м ходу чёрных была вилка.")
    assert claims[0].kind == "motif"
    assert claims[0].motif_type == "fork"
    assert claims[0].plies == (24,)


def test_extract_en_hanging_piece_on_move() -> None:
    claims = extract_attribution_claims(
        "The hanging piece on move 18 was decisive."
    )
    assert claims[0].motif_type == "hanging_piece"
    assert claims[0].plies == (35, 36)


def test_extract_best_move_from_previous_sentence() -> None:
    claims = extract_attribution_claims(
        "11-й ход белых был неточным. Лучше было Be2."
    )
    assert len(claims) == 1
    assert claims[0].kind == "best_move"
    assert claims[0].san == "Be2"
    assert claims[0].plies == (21,)


def test_correct_motif_attribution_is_valid() -> None:
    analyses = [_analysis(24, motifs=["fork"])]
    valid, problems = validate_semantic_claims(
        "На 12-м ходу чёрных была вилка.",
        START,
        analyses=analyses,
    )
    assert valid is True
    assert problems == []


def test_wrong_motif_attribution_is_rejected() -> None:
    analyses = [_analysis(24, motifs=["pin"])]
    valid, problems = validate_semantic_claims(
        "На 12-м ходу чёрных была вилка.",
        START,
        analyses=analyses,
    )
    assert valid is False
    assert any("вилка" in problem for problem in problems)


def test_correct_and_wrong_best_move() -> None:
    analyses = [_analysis(21, best_san="Be2", best_uci="f1e2")]
    valid, _ = validate_semantic_claims(
        "Лучший ход на 11-м ходу белых — Be2.",
        START,
        analyses=analyses,
    )
    assert valid is True

    valid, problems = validate_semantic_claims(
        "Лучший ход на 11-м ходу белых — Nf3.",
        START,
        analyses=analyses,
    )
    assert valid is False
    assert any("nf3" in problem for problem in problems)


def test_best_move_from_pv_is_valid() -> None:
    line = EngineLine(
        multipv=1, depth=10, score_cp=20, move_uci="g1f3", pv=["g1f3", "e7e5"]
    )
    analyses = [
        _analysis(
            1,
            best_san="e4",
            best_uci="e2e4",
            lines=[line],
        )
    ]
    valid, problems = validate_semantic_claims(
        "Лучший ход на 1-м ходу белых — Nf3.",
        START,
        analyses=analyses,
    )
    assert valid is True
    assert problems == []


def test_sentence_without_move_reference_is_skipped() -> None:
    analyses = [_analysis(24, motifs=["pin"])]
    valid, problems = validate_semantic_claims(
        "В позиции была вилка.",
        START,
        analyses=analyses,
    )
    assert valid is True
    assert problems == []


def test_frozen_games_attribution_false_positive_rate() -> None:
    """T-135 DoD: доля FP на 5 замороженных партиях ≤ 5%."""
    import json
    from pathlib import Path

    from app.ingestion import parse_pgn
    from app.motifs import detect_motifs

    fixture = (
        Path(__file__).resolve().parents[1] / "fixtures" / "eval_games.json"
    )
    games = json.loads(fixture.read_text(encoding="utf-8"))["games"]
    claims_total = 0
    false_positives = 0

    for game_payload in games:
        parsed = parse_pgn(game_payload["pgn"])
        analyses: list[MoveAnalysis] = []
        statements: list[str] = []
        for move in parsed.moves:
            motifs = detect_motifs(move.fen)
            analyses.append(
                MoveAnalysis(
                    ply=move.ply,
                    played_move_san=move.san,
                    played_move_uci="a1a1",
                    eval_before=0,
                    eval_after=0,
                    best_move_uci="a1a1",
                    best_move_san=move.san,
                    delta_cp=0,
                    classification="good",
                    motifs=motifs,
                )
            )
            side = "белых" if move.ply % 2 == 1 else "чёрных"
            number = (move.ply + 1) // 2
            for motif in motifs:
                if motif.type in {"fork", "pin"}:
                    statements.append(
                        f"На {number}-м ходу {side} была "
                        f"{'вилка' if motif.type == 'fork' else 'связка'}."
                    )
                elif motif.type == "hanging_piece":
                    statements.append(
                        f"На {number}-м ходу {side} была висящая фигура."
                    )
            statements.append(
                f"Лучший ход на {number}-м ходу {side} — {move.san}."
            )
        for statement in statements:
            claims_total += 1
            valid, _ = validate_semantic_claims(
                statement, parsed.initial_fen, analyses=analyses
            )
            if not valid:
                false_positives += 1

    assert claims_total > 0
    assert false_positives / claims_total <= 0.05


def test_strip_removes_bad_attribution_sentence() -> None:
    cleaned = strip_invalid_claims(
        "На 12-м ходу была вилка. Позиция сложная.", ["вилка"]
    )
    assert "вилка" not in cleaned
    assert "Позиция сложная" in cleaned
