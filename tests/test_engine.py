import numpy as np
import pandas as pd
import pytest

from simulator import engine

DAYS = pd.bdate_range("2024-01-01", periods=5)
FREE = {"A": 0.0, "B": 0.0}


def table(opens, closes, days=DAYS):
    return pd.DataFrame({"open": opens, "close": closes}, index=days, dtype=float)


def series(values, days=DAYS):
    return pd.Series(values, index=days, dtype=float)


def test_trades_at_the_next_open():
    prices = {"A": table([10, 20, 40, 40, 40], [10, 30, 40, 40, 40])}
    result = engine.run(prices, {"A": series([1, 1, 1, 1, 1])}, "2024-01-01", "2024-01-05", 100, FREE)
    day, _name, side, _amount, price = result.trades[0]
    assert (day, side, price) == (DAYS[1], "buy", 20)  # decided on day 1, bought on day 2
    assert result.equity.iloc[1:].tolist() == [100, 150, 200, 200, 200]


def test_the_last_decision_is_never_traded():
    prices = {"A": table([10] * 5, [10] * 5)}
    result = engine.run(prices, {"A": series([0, 0, 0, 0, 1])}, "2024-01-01", "2024-01-05", 100, FREE)
    assert result.trades == []


def test_decision_from_before_the_start_is_used():
    prices = {"A": table([10] * 5, [10] * 5)}
    result = engine.run(prices, {"A": series([1] * 5)}, "2024-01-02", "2024-01-05", 100, FREE)
    assert result.trades[0][0] == DAYS[1]
    assert result.equity.index[0] == DAYS[0] and result.equity.iloc[0] == 100


def test_fees_are_charged_both_ways():
    prices = {"A": table([10] * 5, [10] * 5)}
    result = engine.run(prices, {"A": series([1, 0, 0, 0, 0])}, "2024-01-01", "2024-01-05", 101, {"A": 0.01})
    assert result.equity.iloc[-1] == pytest.approx(99)  # buys 100 for 101, sells 100 for 99
    assert result.fees == pytest.approx(2)


def test_first_day_loss_counts_in_the_return():
    prices = {"A": table([10, 10, 10, 10, 10], [5, 5, 5, 5, 5])}
    early = pd.bdate_range("2023-12-29", periods=1).append(DAYS)
    result = engine.run(
        {"A": pd.concat([table([10], [10], early[:1]), prices["A"]])},
        {"A": series([1] * 6, early)}, "2024-01-01", "2024-01-05", 100, FREE,
    )
    assert result.metrics()["total_return"] == pytest.approx(-0.5)


def test_never_borrows():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2020-01-01", periods=400)
    prices, held = {}, {}
    for name in "ABCD":
        close = 100 * np.exp(np.cumsum(rng.normal(0, 0.04, 400)))
        prices[name] = table(close * rng.uniform(0.95, 1.05, 400), close, days)
        held[name] = series(rng.integers(0, 3, 400) / 2, days)
    result = engine.run(prices, held, "2020-01-01", "2030-01-01", 1000, dict.fromkeys("ABCD", 0.002))
    assert len(result.trades) > 400
    assert result.invested.max() <= 1 + 1e-9
    assert result.invested.min() >= -1e-9


def test_money_adds_up():
    """Rebuild the final value from the trade list alone."""
    rng = np.random.default_rng(2)
    days = pd.bdate_range("2020-01-01", periods=300)
    prices, held = {}, {}
    for name in "ABC":
        close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, 300)))
        prices[name] = table(close * rng.uniform(0.99, 1.01, 300), close, days)
        held[name] = series(rng.integers(0, 2, 300), days)
    fee = dict.fromkeys("ABC", 0.001)
    result = engine.run(prices, held, "2020-01-01", "2030-01-01", 1000, fee)
    cash, shares = 1000.0, dict.fromkeys("ABC", 0.0)
    for _, name, side, amount, price in result.trades:
        sign = 1 if side == "buy" else -1
        cash -= sign * amount + amount * fee[name]
        shares[name] += sign * amount / price
    final = cash + sum(shares[n] * prices[n]["close"].iloc[-1] for n in "ABC")
    assert result.equity.iloc[-1] == pytest.approx(final)


def test_missing_price_delays_the_trade():
    prices = {"A": table([10] * 5, [10] * 5), "B": table([10, 30, 30, 30], [10, 30, 30, 30], DAYS[[0, 2, 3, 4]])}
    held = {"A": series([0] * 5), "B": series([1, 1, 1, 1], DAYS[[0, 2, 3, 4]])}
    result = engine.run(prices, held, "2024-01-01", "2024-01-05", 100, FREE)
    assert [(t[0], t[1]) for t in result.trades] == [(DAYS[2], "B")]


def test_an_asset_that_starts_later_gets_no_slot():
    prices = {"A": table([10] * 5, [10] * 5), "B": table([10] * 3, [10] * 3, DAYS[2:])}
    held = {"A": series([1] * 5), "B": series([1] * 3, DAYS[2:])}
    result = engine.run(prices, held, "2024-01-01", "2024-01-05", 100, FREE)
    assert {t[1] for t in result.trades} == {"A"}
    assert result.invested.iloc[-1] == pytest.approx(1)


def test_metrics_match_hand_worked_numbers():
    equity = series([100, 110, 99, 99, 121])
    m = engine.Result(equity, equity * 0).metrics()
    daily = [0.1, -0.1, 0.0, 121 / 99 - 1]
    assert m["total_return"] == pytest.approx(0.21)
    assert m["max_drawdown"] == pytest.approx(-0.1)
    assert m["sharpe"] == pytest.approx(np.mean(daily) / np.std(daily, ddof=1) * 252**0.5)
    assert m["yearly_return"] == pytest.approx(1.21 ** (252 / 4) - 1)


def test_assets_never_share_money():
    prices = {"A": table([10, 10, 10, 10, 10], [10] * 5), "B": table([10, 10, 20, 40, 40], [10, 20, 40, 40, 40])}
    held = {"A": series([0, 0, 1, 1, 1]), "B": series([1, 0, 0, 0, 0])}
    result = engine.run(prices, held, "2024-01-01", "2024-01-05", 100, FREE)
    assert [(t[1], t[2], round(t[3], 6)) for t in result.trades] == [("B", "buy", 50), ("B", "sell", 100), ("A", "buy", 50)]
    assert result.equity.iloc[-1] == pytest.approx(150)


def test_changing_size_partway():
    prices = {"A": table([10, 10, 20, 20, 20], [10, 20, 20, 20, 20])}
    result = engine.run(prices, {"A": series([1, 0.5, 0.5, 0.5, 0.5])}, "2024-01-01", "2024-01-05", 100, FREE)
    assert [(t[2], t[3]) for t in result.trades] == [("buy", 100), ("sell", 100)]
    assert result.invested.iloc[-1] == pytest.approx(0.5)
