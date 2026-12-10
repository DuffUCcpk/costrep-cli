"""Command line entry point for costrep."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .models import RecordError
from .report import (
    aggregate,
    load_prices,
    load_usage,
    render_table,
    to_json,
    totals_by_day,
    write_sqlite,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="costrep",
        description="Turn token usage logs into cost tables.",
    )
    parser.add_argument("usage", type=Path, help="jsonl file with one usage record per line")
    parser.add_argument("--prices", type=Path, required=True, help="json file with per-model prices")
    parser.add_argument("--format", choices=("table", "json"), default="table")
    parser.add_argument("--group-by", choices=("day-model", "day"), default="day-model")
    parser.add_argument("--db", type=Path, default=None, help="optional sqlite file to write")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        prices = load_prices(args.prices)
        records = load_usage(args.usage)
        rows = aggregate(records, prices)
    except (OSError, RecordError) as exc:
        print(f"costrep: {exc}", file=sys.stderr)
        return 2
    if args.group_by == "day":
        rows = totals_by_day(rows)
    if args.db is not None:
        write_sqlite(args.db, rows)
    if args.format == "json":
        print(to_json(rows))
    else:
        print(render_table(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
