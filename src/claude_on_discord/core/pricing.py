from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_read: float
    cache_write: float


# Dollars per million tokens, from https://platform.claude.com/docs/en/about-claude/pricing (2026-12-19).
PRICES: dict[str, Price] = {
    "claude-fable-5-2": Price(8, 40, 0.20, 10),
    "claude-fable-5-1": Price(10, 50, 0.25, 12.5),
    "claude-opus-5-5": Price(4, 20, 0.20, 5),
    "claude-opus-5": Price(5, 25, 0.50, 6.25),
    "claude-opus-4-8": Price(5, 25, 0.50, 6.25),
    "claude-opus-4-7": Price(5, 25, 0.50, 6.25),
    "claude-sonnet-5-5": Price(2, 10, 0.10, 2.5),
    "claude-sonnet-5": Price(2, 10, 0.20, 2.5),
    "claude-sonnet-4-6": Price(3, 15, 0.30, 3.75),
    "claude-haiku-5-5": Price(0.10, 0.50, 0.01, 0.125),
    "claude-haiku-4-5": Price(1, 5, 0.10, 1.25),
}
# Haiku 5.5 costs more when the prompt is longer than 100,000 tokens.
_HAIKU_LONG = Price(0.50, 2.50, 0.05, 0.625)
_HAIKU_LONG_FROM = 100_000


@dataclass(frozen=True)
class Tokens:
    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write: int = 0

    def __add__(self, o: Tokens) -> Tokens:
        return Tokens(self.input + o.input, self.output + o.output,
                      self.cache_read + o.cache_read, self.cache_write + o.cache_write)


def price_of(model: str) -> Price | None:
    if model in PRICES:
        return PRICES[model]
    return next((p for m, p in PRICES.items() if model.startswith(m + "-20")), None)


def cost(model: str, t: Tokens) -> float | None:
    p = price_of(model)
    if p is None:
        return None
    if model.startswith("claude-haiku-5-5") and t.input + t.cache_read + t.cache_write > _HAIKU_LONG_FROM:
        p = _HAIKU_LONG
    return (t.input * p.input + t.output * p.output + t.cache_read * p.cache_read
            + t.cache_write * p.cache_write) / 1_000_000


def _tokens(u: Any) -> Tokens:
    return Tokens(u.input_tokens or 0, u.output_tokens or 0,
                  getattr(u, "cache_read_input_tokens", 0) or 0,
                  getattr(u, "cache_creation_input_tokens", 0) or 0)


def measure(requested: str, served: str, usage: Any) -> tuple[Tokens, float | None]:
    # After an automatic fallback, each attempt is billed at the price of its own model.
    iterations = getattr(usage, "iterations", None) or []
    if any(i.type == "fallback_message" for i in iterations):
        steps = [(getattr(i, "model", None) or requested, _tokens(i))
                 for i in iterations if i.type in ("message", "fallback_message")]
    else:
        steps = [(served or requested, _tokens(usage))]
    total = Tokens()
    costs = []
    for model, tokens in steps:
        total += tokens
        costs.append(cost(model, tokens))
    return total, None if None in costs else sum(costs)
