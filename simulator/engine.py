"""Runs a strategy across every asset, one day at a time.

The order of each day:
  1. At the open, trade on what the strategy decided at the previous close.
  2. At the close, value the portfolio.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .prices import CRYPTO

FEE = 0.0005  # 0.05% of each trade, for commission and slippage
CRYPTO_FEE = 0.0025
DAYS_PER_YEAR = 252


@dataclass
class Result:
    equity: pd.Series
    invested: pd.Series
    trades: list = field(default_factory=list)
    fees: float = 0.0

    def metrics(self) -> dict:
        daily = self.equity.pct_change().dropna()
        years = len(daily) / DAYS_PER_YEAR
        growth = self.equity.iloc[-1] / self.equity.iloc[0]
        spread = daily.std()
        return {
            "total_return": growth - 1,
            "yearly_return": growth ** (1 / years) - 1,
            "sharpe": daily.mean() / spread * np.sqrt(DAYS_PER_YEAR) if spread > 0 else 0.0,
            "max_drawdown": (self.equity / self.equity.cummax() - 1).min(),
            "invested": self.invested.iloc[1:].mean(),
            "trades": len(self.trades),
            "fees": self.fees,
        }


def run(
    prices: dict[str, pd.DataFrame],
    positions: dict[str, pd.Series],
    start: str,
    end: str,
    cash: float = 100_000.0,
    fees: dict[str, float] | None = None,
) -> Result:
    """Trade `positions` between two dates, starting from cash.

    The cash is split equally between the assets with prices on the first day.
    Each asset then trades only its own share, because markets open at
    different hours: money from a stock sold in the morning can't pay for
    bitcoin bought the evening before. A trade happens only when the wanted
    position changes. There is no borrowing, and cash earns nothing.
    """
    calendar = pd.DatetimeIndex(sorted(set().union(*(df.index for df in prices.values()))))
    days = calendar[(calendar >= start) & (calendar <= end)]
    names = [n for n in prices if prices[n].index[0] <= days[0]]
    share = cash / len(names)
    total, holdings = np.zeros(len(days)), np.zeros(len(days))
    trades, paid = [], 0.0

    for name in names:
        fee = fees[name] if fees else (CRYPTO_FEE if name in CRYPTO else FEE)
        opens = prices[name]["open"].reindex(days).to_numpy()
        closes = prices[name]["close"].reindex(calendar).ffill().reindex(days).to_numpy()
        # Yesterday's decision, or the latest one before it if the asset had no prices.
        wanted = positions[name].reindex(calendar).ffill().shift(1).reindex(days).fillna(0.0).to_numpy()
        money, units, held = share, 0.0, 0.0
        for i, day in enumerate(days):
            price = opens[i]
            if wanted[i] != held and not np.isnan(price):
                amount = wanted[i] * (money + units * price) - units * price
                if amount > 0:
                    amount = min(amount, money / (1 + fee))
                units = 0.0 if wanted[i] == 0 else units + amount / price
                money -= amount + abs(amount) * fee
                paid += abs(amount) * fee
                held = wanted[i]
                trades.append((day, name, "buy" if amount > 0 else "sell", abs(amount), price))
            holdings[i] += units * closes[i]
            total[i] += money + units * closes[i]

    # The first point is the starting cash, before any trade.
    before = calendar[calendar < days[0]]
    first = before[-1] if len(before) else days[0] - pd.Timedelta(days=1)
    index = days.insert(0, first)
    equity = pd.Series(np.insert(total, 0, cash), index)
    invested = pd.Series(np.insert(holdings, 0, 0.0), index) / equity
    return Result(equity, invested, sorted(trades, key=lambda t: t[0]), paid)
