"""Бенчмарк детектора мотивов (T-136, KI-019).

Precision/recall на размеченном наборе FEN для board-only мотивов
(``hanging_piece``, ``fork``). Stockfish/БД не нужны — бенчмарк гоняется в CI.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.motifs.detector import detect_motifs
from app.motifs.models import MotifType

__all__ = [
    "BenchmarkCase",
    "BenchmarkReport",
    "TypeMetrics",
    "evaluate",
    "format_markdown",
    "load_cases",
]

BENCHMARK_TYPES: tuple[MotifType, ...] = ("hanging_piece", "fork")


@dataclass(frozen=True, slots=True)
class BenchmarkCase:
    """Одна размеченная позиция."""

    case_id: str
    fen: str
    phase: str
    expected: frozenset[str]
    source: str = ""


@dataclass(frozen=True, slots=True)
class TypeMetrics:
    """Матрица ошибок и метрики для одного типа мотива."""

    motif_type: str
    tp: int
    fp: int
    fn: int
    tn: int

    @property
    def precision(self) -> float:
        """Доля верных среди предсказанных (1.0, если не было предсказаний)."""
        denominator = self.tp + self.fp
        return 1.0 if denominator == 0 else self.tp / denominator

    @property
    def recall(self) -> float:
        """Доля найденных среди ожидаемых (1.0, если не было positives)."""
        denominator = self.tp + self.fn
        return 1.0 if denominator == 0 else self.tp / denominator

    @property
    def f1(self) -> float:
        """Гармоническое среднее precision/recall."""
        precision, recall = self.precision, self.recall
        return (
            0.0
            if precision + recall == 0
            else 2 * precision * recall / (precision + recall)
        )


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    """Итоги по типам и фазам."""

    total: int
    by_type: dict[str, TypeMetrics]
    by_phase: dict[str, dict[str, TypeMetrics]]


def load_cases(path: str | Path) -> list[BenchmarkCase]:
    """Прочитать JSON-fixture с кейсами."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        BenchmarkCase(
            case_id=str(item["id"]),
            fen=str(item["fen"]),
            phase=str(item.get("phase", "unknown")),
            expected=frozenset(item.get("expected", [])),
            source=str(item.get("source", "")),
        )
        for item in payload["cases"]
    ]


def _metrics(
    cases: Sequence[BenchmarkCase], motif_type: str
) -> TypeMetrics:
    tp = fp = fn = tn = 0
    for case in cases:
        detected = {motif.type for motif in detect_motifs(case.fen)}
        expected = motif_type in case.expected
        found = motif_type in detected
        if expected and found:
            tp += 1
        elif found:
            fp += 1
        elif expected:
            fn += 1
        else:
            tn += 1
    return TypeMetrics(motif_type, tp, fp, fn, tn)


def evaluate(
    cases: Sequence[BenchmarkCase],
    *,
    types: Sequence[str] = BENCHMARK_TYPES,
) -> BenchmarkReport:
    """Посчитать precision/recall по типам и фазам."""
    by_type = {motif_type: _metrics(cases, motif_type) for motif_type in types}
    grouped: dict[str, list[BenchmarkCase]] = defaultdict(list)
    for case in cases:
        grouped[case.phase].append(case)
    by_phase = {
        phase: {
            motif_type: _metrics(phase_cases, motif_type)
            for motif_type in types
        }
        for phase, phase_cases in sorted(grouped.items())
    }
    return BenchmarkReport(len(cases), by_type, by_phase)


def format_markdown(report: BenchmarkReport) -> str:
    """Markdown-таблица для отчёта."""
    lines = [
        "| Тип | TP | FP | FN | TN | Precision | Recall | F1 |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for motif_type, metrics in report.by_type.items():
        lines.append(
            f"| `{motif_type}` | {metrics.tp} | {metrics.fp} | "
            f"{metrics.fn} | {metrics.tn} | {metrics.precision:.2%} | "
            f"{metrics.recall:.2%} | {metrics.f1:.2f} |"
        )
    lines.append("")
    lines.append("| Фаза | Тип | TP | FP | FN | Precision | Recall |")
    lines.append("| :--- | :--- | ---: | ---: | ---: | ---: | ---: |")
    for phase, metrics_by_type in report.by_phase.items():
        for motif_type, metrics in metrics_by_type.items():
            lines.append(
                f"| {phase} | `{motif_type}` | {metrics.tp} | {metrics.fp} | "
                f"{metrics.fn} | {metrics.precision:.2%} | "
                f"{metrics.recall:.2%} |"
            )
    lines.append("")
    lines.append(f"Всего кейсов: **{report.total}**.")
    return "\n".join(lines)


def as_json(report: BenchmarkReport) -> Mapping[str, object]:
    """Сериализуемый снимок отчёта (для baseline/CI)."""
    return {
        "total": report.total,
        "by_type": {
            name: {
                "tp": m.tp,
                "fp": m.fp,
                "fn": m.fn,
                "tn": m.tn,
                "precision": m.precision,
                "recall": m.recall,
                "f1": m.f1,
            }
            for name, m in report.by_type.items()
        },
    }
