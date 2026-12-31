# Contributing

Issues and pull requests are welcome. For anything bigger than a small fix, open an issue first.

## Before opening a pull request

```bash
pip install -e ".[dev]"
ruff check simulator tests
pytest
```

- A new strategy goes in `simulator/strategies.py`. Add it to the future-price test in `tests/test_strategies.py`.
- If a change moves the results, run `python -m simulator.backtest` and update the README table.
