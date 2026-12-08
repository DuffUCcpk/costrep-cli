"""Aggregation, formatting and sqlite export for token cost reports."""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

from .models import CostRow, Price, RecordError, UsageRecord


def load_prices(path: Path) -> Dict[str, Price]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = raw.get("models", raw) if isinstance(raw, dict) else raw
    if isinstance(entries, dict):
        entries = [dict(value, model=key) for key, value in entries.items()]
    prices: Dict[str, Price] = {}
    for entry in entries:
        price = Price.from_dict(entry)
        prices[price.model] = price
    if not prices:
        raise RecordError(f"no prices found in {path}")
    return prices


def load_usage(path: Path) -> List[UsageRecord]:
    records: List[UsageRecord] = []
    with path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RecordError(f"{path}:{number}: invalid json ({exc.msg})") from exc
            records.append(UsageRecord.from_dict(raw))
    return records


def aggregate(records: Iterable[UsageRecord], prices: Dict[str, Price]) -> List[CostRow]:
    rows: Dict[tuple, CostRow] = {}
    missing = set()
    for record in records:
        price = prices.get(record.model)
        if price is None:
            missing.add(record.model)
            continue
        key = (record.day, record.model)
        row = rows.get(key)
        if row is None:
            row = CostRow(day=record.day, model=record.model)
            rows[key] = row
        row.add(record, price)
    if missing:
        raise RecordError("no price for model(s): " + ", ".join(sorted(missing)))
    return sorted(rows.values(), key=lambda row: (row.day, row.model))


def totals_by_day(rows: Sequence[CostRow]) -> List[CostRow]:
    days: Dict[date, CostRow] = {}
    for row in rows:
        day_row = days.get(row.day)
        if day_row is None:
            day_row = CostRow(day=row.day, model="*")
            days[row.day] = day_row
        day_row.input_tokens += row.input_tokens
        day_row.output_tokens += row.output_tokens
        day_row.cost += row.cost
    return sorted(days.values(), key=lambda row: row.day)


def render_table(rows: Sequence[CostRow]) -> str:
    header = f"{'day':<12}{'model':<24}{'in':>10}{'out':>10}{'cost':>12}"
    lines = [header, "-" * len(header)]
    for row in rows:
        lines.append(
            f"{row.day.isoformat():<12}{row.model:<24}"
            f"{row.input_tokens:>10}{row.output_tokens:>10}{row.cost:>12.4f}"
        )
    return "\n".join(lines)


def to_json(rows: Sequence[CostRow]) -> str:
    payload = [
        {
            "day": row.day.isoformat(),
            "model": row.model,
            "input_tokens": row.input_tokens,
            "output_tokens": row.output_tokens,
            "cost_usd": round(row.cost, 6),
        }
        for row in rows
    ]
    return json.dumps(payload, indent=2)


def write_sqlite(path: Path, rows: Sequence[CostRow]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS daily_costs ("
            "day TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER NOT NULL,"
            "output_tokens INTEGER NOT NULL, cost_usd REAL NOT NULL,"
            "PRIMARY KEY (day, model))"
        )
        connection.executemany(
            "INSERT OR REPLACE INTO daily_costs VALUES (?, ?, ?, ?, ?)",
            [
                (row.day.isoformat(), row.model, row.input_tokens, row.output_tokens, row.cost)
                for row in rows
            ],
        )
        connection.commit()
    finally:
        connection.close()
