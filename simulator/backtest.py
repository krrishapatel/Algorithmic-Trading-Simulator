"""Tune each strategy on 2015-2020, then test it once on 2021-2026.

    python -m simulator.backtest

Prints the results and saves them to docs/results.json for the dashboard.
"""

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import engine, prices, strategies

TUNE = ("2015-01-01", "2020-12-31")
TEST = ("2021-01-01", "2026-12-30")
RESULTS = Path(__file__).resolve().parent.parent / "docs" / "results.json"

GRIDS = {
    "vwap_momentum": {"days": [10, 20, 50, 100, 200]},
    "mean_reversion": {"days": [10, 20, 50], "width": [1.0, 1.5, 2.0], "oversold": [30, 40]},
}


def positions(rule, tables: dict, **settings) -> dict:
    return {name: rule(df, **settings) for name, df in tables.items()}


def tune(name: str, tables: dict) -> dict:
    """Pick the settings with the best Sharpe ratio, seeing only the tuning years."""
    early = {n: df.loc[: TUNE[1]] for n, df in tables.items()}
    early = {n: df for n, df in early.items() if len(df)}
    grid = GRIDS[name]
    choices = [dict(zip(grid, values)) for values in itertools.product(*grid.values())]
    rule = getattr(strategies, name)

    def score(settings):
        return engine.run(early, positions(rule, early, **settings), *TUNE).metrics()["sharpe"]

    return max(choices, key=score)


def sharpe_gap(a: pd.Series, b: pd.Series, block: int = 20, runs: int = 5000, seed: int = 0) -> list[float]:
    """95% range for how much higher a's Sharpe ratio is than b's.

    Redraws the test years in 20-day blocks, keeping the two paired by day.
    """
    daily = np.column_stack([a.pct_change().dropna(), b.pct_change().dropna()])
    n = len(daily)
    starts = np.random.default_rng(seed).integers(0, n, (runs, -(-n // block)))
    gaps = []
    for row in starts:
        sample = daily[((row[:, None] + np.arange(block)) % n).ravel()[:n]]
        sharpe = sample.mean(0) / sample.std(0, ddof=1) * np.sqrt(engine.DAYS_PER_YEAR)
        gaps.append(sharpe[0] - sharpe[1])
    return [float(x) for x in np.percentile(gaps, [2.5, 97.5])]


def backtest(tables: dict) -> dict:
    best = {name: tune(name, tables) for name in GRIDS}
    trend, dip = best["vwap_momentum"], best["mean_reversion"]
    wanted = {
        "VWAP momentum": (positions(strategies.vwap_momentum, tables, **trend), trend),
        "Mean reversion": (positions(strategies.mean_reversion, tables, **dip), dip),
        "Combined": (
            positions(strategies.combined, tables, trend_days=trend["days"], **dip),
            {"trend_days": trend["days"], **dip},
        ),
        "Buy and hold": (positions(strategies.buy_and_hold, tables), {}),
    }
    spy = {"SPY": tables["SPY"]}
    output = {"tune": TUNE, "test": TEST, "strategies": {}}
    runs = {}
    for name, (held, settings) in wanted.items():
        runs[name] = {k: engine.run(tables, held, *years) for k, years in (("tune", TUNE), ("test", TEST))}
        output["strategies"][name] = {"settings": settings}
    runs["SPY only"] = {
        k: engine.run(spy, positions(strategies.buy_and_hold, spy), *years) for k, years in (("tune", TUNE), ("test", TEST))
    }
    output["strategies"]["SPY only"] = {"settings": {}}
    for name, pair in runs.items():
        entry = output["strategies"][name]
        for period, result in pair.items():
            weekly = result.equity.iloc[::5]
            if weekly.index[-1] != result.equity.index[-1]:
                weekly = pd.concat([weekly, result.equity.iloc[-1:]])
            entry[period] = {
                **{k: v if isinstance(v, int) else round(float(v), 6) for k, v in result.metrics().items()},
                "equity": [[str(day.date()), round(value)] for day, value in weekly.items()],
            }
        if name not in ("Buy and hold", "SPY only"):
            low, high = sharpe_gap(pair["test"].equity, runs["Buy and hold"]["test"].equity)
            entry["sharpe_gap"] = [round(low, 2), round(high, 2)]
    return output


def show(output: dict) -> None:
    for period in ("tune", "test"):
        print(f"\n{'Tuning' if period == 'tune' else 'Test'} years, {output[period][0][:4]}-{output[period][1][:4]}")
        print(f"{'':16}{'per year':>10}{'Sharpe':>8}{'worst drop':>12}{'invested':>10}{'trades':>8}{'fees':>10}")
        for name, entry in output["strategies"].items():
            m = entry[period]
            print(
                f"{name:16}{m['yearly_return']:>10.1%}{m['sharpe']:>8.2f}{m['max_drawdown']:>12.1%}"
                f"{m['invested']:>10.0%}{m['trades']:>8}{m['fees']:>10,.0f}"
            )
    print("\nSharpe ratio compared with buy and hold in the test years (95% range):")
    for name, entry in output["strategies"].items():
        if "sharpe_gap" in entry:
            print(f"  {name:16}{entry['sharpe_gap'][0]:+.2f} to {entry['sharpe_gap'][1]:+.2f}   settings {entry['settings']}")


if __name__ == "__main__":
    results = backtest(prices.load())
    RESULTS.write_text(json.dumps(results, separators=(",", ":")))
    show(results)
