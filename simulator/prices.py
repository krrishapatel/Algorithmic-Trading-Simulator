"""Download and load daily prices for ten assets.

    python -m simulator.prices

Files are saved to data/, which git ignores.
"""

import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
START, END = "2015-01-01", "2026-12-30"

ASSETS = {
    "AAPL": "AAPL",
    "MSFT": "MSFT",
    "GOOGL": "GOOGL",
    "TSLA": "TSLA",
    "NVDA": "NVDA",
    "SPY": "SPY",
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "EURUSD": "EURUSD=X",
    "GOLD": "GC=F",
}
CRYPTO = {"BTC", "ETH"}


def parse(raw: dict) -> pd.DataFrame:
    """Turn a Yahoo Finance chart response into a table of daily prices.

    Yahoo already adjusts for splits. This also adjusts all four prices for
    dividends, so holding a stock earns its dividends.
    """
    result = raw["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    zone = result["meta"]["exchangeTimezoneName"]
    days = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(zone)
    df = pd.DataFrame(
        {k: quote[k] for k in ("open", "high", "low", "close", "volume")},
        index=days.tz_localize(None).normalize(),
        dtype=float,
    )
    df.index.name = "date"
    ratio = pd.Series(result["indicators"]["adjclose"][0]["adjclose"], df.index, dtype=float) / df["close"]
    for column in ("open", "high", "low", "close"):
        df[column] *= ratio
    df = df.dropna(subset=["open", "close"])
    return df[~df.index.duplicated(keep="first")].loc[START:END]


def download() -> None:
    DATA.mkdir(exist_ok=True)
    first = int(datetime.fromisoformat(START).replace(tzinfo=timezone.utc).timestamp())
    last = int(datetime.fromisoformat(END).replace(tzinfo=timezone.utc).timestamp()) + 86400
    for name, ticker in ASSETS.items():
        url = (
            f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}"
            f"?period1={first}&period2={last}&interval=1d"
        )
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            df = parse(json.load(response))
        df.to_csv(DATA / f"{name}.csv")
        print(f"{name:7} {len(df)} days, {df.index[0].date()} to {df.index[-1].date()}")


def load() -> dict[str, pd.DataFrame]:
    """Read the saved prices, keeping only days the US stock market was open."""
    missing = [name for name in ASSETS if not (DATA / f"{name}.csv").exists()]
    if missing:
        raise SystemExit(f"No prices for {', '.join(missing)}. Run: python -m simulator.prices")
    tables = {n: pd.read_csv(DATA / f"{n}.csv", index_col="date", parse_dates=True) for n in ASSETS}
    days = tables["SPY"].index
    return {name: df[df.index.isin(days)] for name, df in tables.items()}


if __name__ == "__main__":
    download()
