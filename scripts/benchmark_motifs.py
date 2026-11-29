"""CLI бенчмарка детектора мотивов (T-136).

Примеры:
    python scripts/benchmark_motifs.py --check
    python scripts/benchmark_motifs.py --report docs/development/reports/MOTIF_BENCHMARK.md
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.motifs.benchmark import (
    as_json,
    evaluate,
    format_markdown,
    load_cases,
)

DEFAULT_FIXTURE = Path("tests/fixtures/motif_benchmark.json")


def main(argv: Sequence[str] | None = None) -> int:
    """Посчитать метрики; ``--check`` вернёт 1 при нарушении порогов."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--min-precision", type=float, default=0.80)
    parser.add_argument("--min-recall", type=float, default=0.80)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    report = evaluate(load_cases(args.fixtures))
    markdown = format_markdown(report)
    print(markdown)

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(markdown + "\n", encoding="utf-8")
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(as_json(report), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    if not args.check:
        return 0
    failed = [
        f"{name}: precision={m.precision:.2%} < {args.min_precision:.0%}"
        for name, m in report.by_type.items()
        if m.precision < args.min_precision
    ] + [
        f"{name}: recall={m.recall:.2%} < {args.min_recall:.0%}"
        for name, m in report.by_type.items()
        if m.recall < args.min_recall
    ]
    for message in failed:
        print(f"FAIL: {message}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
