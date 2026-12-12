"""Tests for the cost reporter parsing and aggregation."""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from costrep.models import Price, RecordError, UsageRecord
from costrep.report import (
    aggregate,
    load_prices,
    load_usage,
    render_table,
    to_json,
    totals_by_day,
)


def write_text(tmp: Path, name: str, text: str) -> Path:
    path = tmp / name
    path.write_text(text, encoding="utf-8")
    return path


class PriceTest(unittest.TestCase):
    def test_cost_uses_millions(self):
        price = Price(model="m", input_per_million=2.0, output_per_million=4.0)
        self.assertAlmostEqual(price.cost(1_000_000, 500_000), 4.0)

    def test_negative_price_rejected(self):
        with self.assertRaises(RecordError):
            Price.from_dict({"model": "m", "input_per_million": -1, "output_per_million": 0})


class UsageTest(unittest.TestCase):
    def test_missing_token_fields_default_to_zero(self):
        record = UsageRecord.from_dict({"model": "m", "date": "2024-05-01"})
        self.assertEqual(record.total_tokens, 0)
        self.assertEqual(record.day, date(2024, 5, 1))

    def test_bad_date_is_reported(self):
        with self.assertRaises(RecordError):
            UsageRecord.from_dict({"model": "m", "date": "not-a-date"})


class AggregateTest(unittest.TestCase):
    def setUp(self):
        self.prices = {"m": Price(model="m", input_per_million=1.0, output_per_million=2.0)}
        self.records = [
            UsageRecord.from_dict(
                {"model": "m", "date": "2024-05-01", "input_tokens": 1000, "output_tokens": 0}
            ),
            UsageRecord.from_dict(
                {"model": "m", "date": "2024-05-01", "input_tokens": 1000, "output_tokens": 0}
            ),
            UsageRecord.from_dict(
                {"model": "m", "date": "2024-05-02", "input_tokens": 0, "output_tokens": 1000}
            ),
        ]

    def test_rows_are_grouped_by_day_and_model(self):
        rows = aggregate(self.records, self.prices)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].input_tokens, 2000)
        self.assertAlmostEqual(rows[0].cost, 0.002)

    def test_daily_totals_collapse_models(self):
        rows = aggregate(self.records, self.prices)
        days = totals_by_day(rows)
        self.assertEqual([row.day.isoformat() for row in days], ["2024-05-01", "2024-05-02"])

    def test_unknown_model_raises(self):
        records = [UsageRecord.from_dict({"model": "ghost", "date": "2024-05-01"})]
        with self.assertRaises(RecordError):
            aggregate(records, self.prices)


class FileTest(unittest.TestCase):
    def test_load_prices_accepts_model_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = json.dumps({"m": {"input_per_million": 1, "output_per_million": 1}})
            path = write_text(Path(tmp), "prices.json", body)
            prices = load_prices(path)
        self.assertIn("m", prices)

    def test_blank_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = '\n{"model": "m", "date": "2024-05-01"}\n\n'
            path = write_text(Path(tmp), "usage.jsonl", body)
            records = load_usage(path)
        self.assertEqual(len(records), 1)

    def test_render_and_json_agree_on_the_day(self):
        record = UsageRecord.from_dict({"model": "m", "date": "2024-05-01", "input_tokens": 5})
        rows = aggregate([record], {"m": Price("m", 1.0, 1.0)})
        self.assertIn("2024-05-01", render_table(rows))
        self.assertEqual(json.loads(to_json(rows))[0]["model"], "m")


if __name__ == "__main__":
    unittest.main()
