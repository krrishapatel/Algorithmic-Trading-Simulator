# How it works

What the dashboard simulator does on each update. The code is in `trading_dashboard.py`. No real market data or money is involved.

1. **Prices.** Each of the ten assets takes a random step. The step size depends on the asset type, its sector and the current market sentiment, and 30% of steps are drawn with double the volatility.
2. **Indicators.** VWAP is computed over the last 20 points and RSI over 14.
3. **Signals.** It buys when the price is more than 1% below VWAP and RSI is under 35, and sells when the price is more than 1% above VWAP and RSI is over 65. Past 2%, the order size doubles. Unusual volume also adjusts the size.
4. **Risk checks.** One trade is capped at 15% of portfolio value. Trades are skipped while the latest update shows a loss of more than 3%.
5. **Execution.** Trades fill at the simulated price with a 0.1% fee. The portfolio starts with $1,000,000 and never shorts.
6. **Metrics.** Total value, Sharpe ratio, max drawdown and win rate are recalculated from the last 200 updates.

`trading_simulator.py` is a separate version with its own VWAP momentum and Bollinger Band strategies.
