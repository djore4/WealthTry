import numpy as np
import polars as pl
import pytest

from edgelab import viability as v


def klines(prices):
    t = np.arange(len(prices), dtype=np.int64) * v.MIN
    return pl.DataFrame({"event_time": t, "available_at": t + v.MIN, "open": prices, "close": prices})


def test_breakeven_formula():
    assert v.breakeven(13, 65) == pytest.approx(0.6)
    assert v.breakeven(0, 50) == 0.5


def test_breakeven_is_where_expected_value_is_zero():
    p, m, c = v.breakeven(13, 68), 68, 13
    assert p * m - (1 - p) * m - c == pytest.approx(0)


def test_moves_do_not_overlap_and_match_by_hand():
    prices = np.full(61, 100.0)
    prices[15:30], prices[30:] = 101.0, 99.99
    m = v.moves(klines(prices), 15)
    assert m["decision_time"].to_list() == [0, 15 * v.MIN, 30 * v.MIN, 45 * v.MIN]
    assert m["ret_bp"].to_list() == pytest.approx([100, -100, 0, 0], abs=1e-6)


def test_missing_exit_is_dropped_not_filled():
    k = klines(np.full(61, 100.0)).filter(pl.col("event_time") != 30 * v.MIN)
    assert v.moves(k, 15)["decision_time"].to_list() == [0, 45 * v.MIN]


def test_volatility_state_does_not_see_the_future():
    rng = np.random.default_rng(7)
    prices = 100 * np.exp(np.cumsum(rng.normal(0, 1e-4, 60 * 3000)))
    cut = 60 * 2600
    changed = prices.copy()
    changed[cut:] *= np.exp(np.cumsum(rng.normal(0, 1e-2, len(prices) - cut)))
    a, b = v.volatility_state(klines(prices)), v.volatility_state(klines(changed))
    past = pl.col("available_at") <= cut * v.MIN
    assert a.filter(past).height > 100
    assert a.filter(past).equals(b.filter(past))
    assert not a.equals(b)
