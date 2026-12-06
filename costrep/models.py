"""Dataclasses used across the cost reporter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Dict


TOKENS_PER_MILLION = 1_000_000


class RecordError(ValueError):
    """Raised when a usage line or price entry cannot be parsed."""


@dataclass(frozen=True)
class Price:
    model: str
    input_per_million: float
    output_per_million: float

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (
            input_tokens / TOKENS_PER_MILLION * self.input_per_million
            + output_tokens / TOKENS_PER_MILLION * self.output_per_million
        )

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "Price":
        try:
            model = str(raw["model"]).strip()
            input_rate = float(raw["input_per_million"])
            output_rate = float(raw["output_per_million"])
        except KeyError as exc:
            raise RecordError(f"price entry missing field: {exc.args[0]}") from exc
        except (TypeError, ValueError) as exc:
            raise RecordError(f"price entry for {raw.get('model')!r} is not numeric") from exc
        if not model:
            raise RecordError("price entry needs a model name")
        if input_rate < 0 or output_rate < 0:
            raise RecordError(f"price entry for {model} cannot be negative")
        return cls(model=model, input_per_million=input_rate, output_per_million=output_rate)


@dataclass(frozen=True)
class UsageRecord:
    model: str
    day: date
    input_tokens: int
    output_tokens: int
    label: str = ""

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "UsageRecord":
        try:
            model = str(raw["model"]).strip()
            day = date.fromisoformat(str(raw["date"]))
            input_tokens = int(raw.get("input_tokens", 0))
            output_tokens = int(raw.get("output_tokens", 0))
        except KeyError as exc:
            raise RecordError(f"usage line missing field: {exc.args[0]}") from exc
        except (TypeError, ValueError) as exc:
            raise RecordError(f"usage line has an unreadable value: {exc}") from exc
        if not model:
            raise RecordError("usage line needs a model name")
        if input_tokens < 0 or output_tokens < 0:
            raise RecordError(f"usage line for {model} cannot be negative")
        return cls(
            model=model,
            day=day,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            label=str(raw.get("label", "")),
        )


@dataclass
class CostRow:
    day: date
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0

    def add(self, record: UsageRecord, price: Price) -> None:
        self.input_tokens += record.input_tokens
        self.output_tokens += record.output_tokens
        self.cost += price.cost(record.input_tokens, record.output_tokens)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens
