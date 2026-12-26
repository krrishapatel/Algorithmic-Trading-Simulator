# Algorithmic Trading Simulator

A multi-asset trading simulator in plain Python. Prices are simulated (random walks with volatility that varies by asset type and market sentiment), and a set of rule-based strategies trades against them under simple risk limits. There is a terminal demo and a small web dashboard.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)

## Run it

Python 3.11+. Everything uses the standard library, so there is nothing to install.

```bash
git clone https://github.com/krrishapatel/Algorithmic-Trading-Simulator.git
cd Algorithmic-Trading-Simulator

# Terminal demo with a basic VWAP strategy
python3 simple_demo.py

# Web dashboard
python3 trading_dashboard.py
```

The dashboard runs at http://localhost:8001. Click Start Trading to begin the simulation.

## What it simulates

Ten assets with set starting prices: AAPL, MSFT, GOOGL, TSLA, NVDA (stocks), BTC and ETH (crypto), EUR/USD (forex), GOLD (commodity) and SPY (ETF).

Strategies:

- VWAP + momentum: trades on the price's deviation from a 20-period VWAP, combined with trend.
- Mean reversion: Bollinger Bands (2 standard deviations) plus a 14-period RSI.
- Signal combination: VWAP deviation, RSI and volume signals are combined into a signal strength, which also sets position size.

Risk limits (configurable):

- One trade is capped at 15% of portfolio value.
- Trades are skipped while the latest update shows a loss of more than 3%.

The dashboard tracks total value, cash, daily and total P&L, Sharpe ratio, max drawdown, win rate, and a bullish/bearish/neutral sentiment that feeds back into price volatility. It also generates simulated news events. Price history is kept in rolling windows of 200 points, and the simulation runs on a background thread so the page can poll for updates.

## Files

```
trading_simulator.py    # Strategy classes, RiskManager, AdvancedTradingSimulator
trading_dashboard.py    # Simulator + HTTP server and dashboard page (Chart.js)
simple_demo.py          # Terminal demo
demo.py                 # Runs the dashboard's simulator in the terminal, falls back to a basic demo
```

## Changing the risk settings

In `trading_dashboard.py`:

```python
self.portfolio = {
    'max_position_size': 0.15,    # 15% max per trade
    'daily_loss_limit': 0.03,     # skip trades after a 3% loss
}
```

## Screenshots

![Dashboard](images/dashboard-screenshot.png)

![Charts](images/chart1.png)
![Charts](images/chart2.png)
