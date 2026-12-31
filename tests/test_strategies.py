import numpy as np
import pandas as pd
import pytest
from backtest_checker import check

from simulator import backtest, prices, strategies


def market(seed, days=700):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.02, days)))
    start = close * np.exp(rng.normal(0, 0.005, days))
    return pd.DataFrame(
        {
            "open": start,
            "high": np.maximum(start, close) * 1.003,
            "low": np.minimum(start, close) * 0.997,
            "close": close,
            "volume": rng.integers(1_000, 10_000, days).astype(float),
        },
        index=pd.bdate_range("2018-01-01", periods=days, name="date"),
    )


@pytest.mark.parametrize("name", ["vwap_momentum", "mean_reversion", "combined"])
@pytest.mark.parametrize("seed", [0, 1])
def test_never_uses_future_prices(name, seed):
    rule = getattr(strategies, name)
    result = check(rule, market(seed), timing="signal")
    assert not result.leaked, result.cause


def test_checker_catches_a_cheating_rule():
    def cheat(df):
        return (df["close"].shift(-1) > df["close"]).astype(float)

    assert check(cheat, market(0), timing="signal").leaked


@pytest.mark.parametrize("name", ["vwap_momentum", "mean_reversion", "combined"])
def test_each_rule_trades_and_stays_between_0_and_1(name):
    held = getattr(strategies, name)(market(3))
    assert held.between(0, 1).all()
    assert held.nunique() > 1


def test_vwap_by_hand():
    df = pd.DataFrame({"close": [10.0, 20.0, 40.0], "volume": [1.0, 3.0, 1.0]})
    assert strategies.vwap(df, 2).iloc[1:].tolist() == [17.5, 25.0]


def test_vwap_without_volume_is_a_plain_average():
    df = pd.DataFrame({"close": [10.0, 20.0, 40.0], "volume": [0.0, 0.0, 0.0]})
    assert strategies.vwap(df, 2).iloc[1:].tolist() == [15, 30]


def test_slope_by_hand():
    assert strategies.slope(pd.Series([1.0, 3.0, 5.0, 4.0]), 3).iloc[2:].tolist() == pytest.approx([2, 0.5])


def test_rsi_by_hand():
    values = strategies.rsi(pd.Series([10.0, 11.0, 12.0, 11.0, 11.0]), 2)
    assert values.iloc[2:].tolist() == pytest.approx([100, 50, 0])
    assert strategies.rsi(pd.Series([5.0] * 5), 2).iloc[-1] == 50


def test_mean_reversion_buys_the_drop_and_sells_at_the_average():
    close = pd.Series([100.0, 101.0] * 15 + [98, 94, 88, 90, 93, 99, 102])
    held = strategies.mean_reversion(pd.DataFrame({"close": close}), 20, 2.0, 30)
    assert held.iloc[:30].sum() == 0
    assert held.iloc[32] == 1 and held.iloc[33] == 1
    assert held.iloc[-1] == 0


def test_tuning_never_sees_the_test_years():
    tables = {n: market(i, 2400).set_axis(pd.bdate_range("2015-01-02", periods=2400)) for i, n in enumerate(["AAPL", "SPY"])}
    changed = {n: df.copy() for n, df in tables.items()}
    for df in changed.values():
        df.loc["2021":] *= 5
    for name in backtest.GRIDS:
        assert backtest.tune(name, tables) == backtest.tune(name, changed)


def test_dividends_are_added_to_the_prices():
    raw = {"chart": {"result": [{
        "timestamp": [1704205800, 1704292200],
        "meta": {"exchangeTimezoneName": "America/New_York"},
        "indicators": {
            "quote": [{"open": [100, 98], "high": [101, 99], "low": [99, 97], "close": [100, 98], "volume": [5, 6]}],
            "adjclose": [{"adjclose": [98, 98]}],
        },
    }]}}
    df = prices.parse(raw)
    assert df["close"].tolist() == [98, 98]
    assert df["open"].tolist() == [98, 98]
    assert [str(d.date()) for d in df.index] == ["2024-01-02", "2024-01-03"]
