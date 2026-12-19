import time
from types import SimpleNamespace as NS

import pytest

from claude_on_discord.core.pricing import Tokens, cost, measure


def test_cost():
    assert cost("claude-opus-5-5", Tokens(1_000_000, 1_000_000)) == 24
    assert cost("claude-haiku-5-5", Tokens(100_000)) == pytest.approx(0.01)
    assert cost("claude-haiku-5-5", Tokens(1, 0, 100_000)) == pytest.approx((0.5 + 100_000 * 0.05) / 1e6)
    assert cost("claude-haiku-4-5-20251001", Tokens(1_000_000)) == 1
    assert cost("claude-unknown-9", Tokens(5)) is None


def test_each_fallback_attempt_is_billed_at_its_own_price():
    def attempt(kind, model, read, written):
        return NS(type=kind, model=model, input_tokens=read, output_tokens=written, cache_read_input_tokens=0,
                  cache_creation_input_tokens=0)
    usage = NS(input_tokens=1000, output_tokens=100, iterations=[
        attempt("message", "claude-sonnet-5-5", 1000, 10),
        attempt("fallback_message", "claude-opus-4-8", 1000, 100)])
    tokens, amount = measure("claude-sonnet-5-5", "claude-opus-4-8", usage)
    assert tokens == Tokens(2000, 110)
    assert amount == pytest.approx((1000 * 2 + 10 * 10 + 1000 * 5 + 100 * 25) / 1e6)


@pytest.fixture
def filled(usage):
    def add(days_ago, key="k1", model="claude-haiku-5-5", amount=1.0, ok=True):
        usage.record(key_id=key, channel="#a", model=model, tokens=Tokens(10, 5, 3), cost=amount, seconds=2, ok=ok,
                     ts=time.time() - days_ago * 86400)
    add(0)
    add(0, key="k2", model="claude-unknown-9", amount=None)
    add(6, amount=2.0)
    add(8, amount=4.0)
    add(0, ok=False, amount=0.0)
    return usage


def test_totals(filled):
    report = filled.report(7)
    total = report["total"]
    assert (total["calls"], total["cost"], total["errors"], total["unpriced"]) == (4, 3.0, 1, 1)
    assert total["input"] == 4 * 13
    assert report["previous"]["cost"] == 4.0
    assert filled.report(7, "k2")["total"]["calls"] == 1
    assert report["month_cost"] >= 1.0


def test_daily_series_includes_quiet_days(filled):
    series = filled.report(7)["series"]
    assert len(series) == 7
    assert series[-1]["calls"] == 3 and series[0]["cost"] == 2.0 and series[3]["calls"] == 0


def test_breakdown_is_sorted_by_cost(filled):
    report = filled.report(7)
    assert [(m["name"], m["calls"]) for m in report["models"]] == [("claude-haiku-5-5", 3), ("claude-unknown-9", 1)]
    assert [c["name"] for c in report["channels"]] == ["#a"]


def test_clear(filled):
    filled.clear()
    assert filled.report(7)["total"]["calls"] == 0 and filled.month_cost() == 0
