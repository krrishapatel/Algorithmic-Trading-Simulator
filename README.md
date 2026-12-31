# Algorithmic Trading Simulator

[![CI](https://github.com/krrishapatel/Algorithmic-Trading-Simulator/actions/workflows/ci.yml/badge.svg)](https://github.com/krrishapatel/Algorithmic-Trading-Simulator/actions/workflows/ci.yml)

Tests simple trading strategies on 12 years of real daily prices, and compares them with just buying and holding.

![Portfolio value from 2021 to 2026 for three strategies, buy and hold, and SPY](docs/results.png)

## Results

Settings were tuned on 2015-2020. These are the years after that, 2021-2026, starting with $100,000:

| | Per year | Sharpe | Worst drop | Money invested |
|---|---|---|---|---|
| VWAP momentum | 10.5% | 0.67 | -22.5% | 45% |
| Mean reversion | 0.8% | 0.13 | -17.6% | 21% |
| Combined | 6.0% | 0.58 | -19.3% | 34% |
| Buy and hold, same assets | 18.9% | 0.71 | -50.6% | 100% |
| SPY only | 13.3% | 0.82 | -24.5% | 100% |

Buying and holding made the most money. VWAP momentum had less than half its worst drop, with less than half the money invested. None of the strategies has a Sharpe ratio that is clearly different from buy and hold: for VWAP momentum, the 95% range for the gap is -0.66 to +0.53.

VWAP momentum had a Sharpe ratio of 1.74 in the years it was tuned on and 0.67 in the years after, which is why the two are kept apart.

## Run it

Python 3.10+.

```bash
git clone https://github.com/krrishapatel/Algorithmic-Trading-Simulator.git
cd Algorithmic-Trading-Simulator
pip install -e .

python -m simulator.prices      # download prices from Yahoo Finance (about 3 MB)
python -m simulator.backtest    # tune, test and print the results (about 10 seconds)
python -m http.server 8001 --directory docs    # charts at http://localhost:8001
```

The charts also work without downloading anything, from the saved results.

## Strategies

Ten assets: AAPL, MSFT, GOOGL, TSLA, NVDA, SPY, BTC, ETH, EUR/USD and gold.

- **VWAP momentum:** hold while the price is above its 20-day volume-weighted average and the 20-day trend is up.
- **Mean reversion:** buy when the price falls below its lower Bollinger Band and the 14-day RSI is low. Sell when it's back at its average.
- **Combined:** half the money on each.

## How the test works

- **No future prices.** A strategy decides at the close and trades at the next open. [Backtest Checker](https://github.com/krrishapatel/Backtest-Checker) rewrites future prices and confirms no earlier decision changes. It runs in the tests, and I also ran it on the real prices of all ten assets.
- **Fees.** Every trade costs 0.05%, or 0.25% for crypto. At double the fees, VWAP momentum makes 8.4% a year.
- **Separate money.** The cash is split equally, and each asset trades only its own share. Markets open at different hours, so this keeps a morning stock sale from paying for bitcoin bought the evening before.
- **Tuning.** 5 settings for VWAP momentum and 18 for mean reversion are scored on 2015-2020 only.

## Limits

- I picked these assets knowing some of them did very well. Without NVDA, TSLA, BTC and ETH, buy and hold makes 13.6% a year and VWAP momentum 5.0%.
- Cash earns no interest, and taxes are left out. The strategies hold a lot of cash.
- Fees are estimates. Gold is a futures price, and the cost of moving between contracts is left out.
- ETH prices start in November 2017, so it is only in the test years.

## Files

```
simulator/prices.py        download and load prices
simulator/strategies.py    the trading rules
simulator/engine.py        trades, fees and portfolio value
simulator/backtest.py      tuning, testing and results
docs/                      the charts and saved results
tests/                     29 tests, including the future-price check
```
