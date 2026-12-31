"""The trading rules.

Each one takes a table of daily prices and returns how much of the asset to
hold, from 0 to 1. A day's answer uses prices up to that day's close, and the
engine trades on it the next morning.
"""

import numpy as np
import pandas as pd


def vwap(df: pd.DataFrame, days: int) -> pd.Series:
    """Average price over the last `days`, weighted by volume."""
    volume = df["volume"].fillna(0)
    total = volume.rolling(days).sum()
    weighted = (df["close"] * volume).rolling(days).sum() / total.where(total > 0)
    return weighted.fillna(df["close"].rolling(days).mean())  # currencies have no volume


def slope(prices: pd.Series, days: int) -> pd.Series:
    """Slope of the best-fit line through the last `days` prices."""
    x = np.arange(days) - (days - 1) / 2
    return prices.rolling(days).apply(lambda y: x @ y / (x @ x), raw=True)


def rsi(prices: pd.Series, days: int = 14) -> pd.Series:
    """Relative Strength Index: 0 is all losses lately, 100 is all gains."""
    change = prices.diff()
    gain = change.clip(lower=0).rolling(days).mean()
    loss = -change.clip(upper=0).rolling(days).mean()
    total = gain + loss
    return (100 * gain / total.where(total > 0)).where(total.isna() | (total > 0), 50.0)


def vwap_momentum(df: pd.DataFrame, days: int = 20) -> pd.Series:
    """Hold while the price is above its VWAP and trending up."""
    up = (df["close"] > vwap(df, days)) & (slope(df["close"], days) > 0)
    return up.astype(float)


def mean_reversion(df: pd.DataFrame, days: int = 20, width: float = 2.0, oversold: float = 30) -> pd.Series:
    """Buy a sharp drop below the lower Bollinger Band, sell back at the average."""
    close = df["close"]
    average = close.rolling(days).mean()
    lower = average - width * close.rolling(days).std(ddof=0)
    position = pd.Series(np.nan, df.index)
    position[close >= average] = 0.0
    position[(close < lower) & (rsi(close) < oversold)] = 1.0
    return position.ffill().fillna(0.0)


def combined(df: pd.DataFrame, trend_days: int = 20, days: int = 20, width: float = 2.0, oversold: float = 30) -> pd.Series:
    """Half the money on each of the two rules above."""
    return 0.5 * vwap_momentum(df, trend_days) + 0.5 * mean_reversion(df, days, width, oversold)


def buy_and_hold(df: pd.DataFrame) -> pd.Series:
    return pd.Series(1.0, df.index)
