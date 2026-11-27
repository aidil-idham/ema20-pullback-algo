# 20 EMA Pullback Swing Trading Algo

A rules-based swing trading system that scans for trend-continuation pullbacks to the rising 20 EMA, sizes positions with strict 1% risk, and executes on the **moomoo OpenAPI**. It runs in **paper trading (SIMULATE) only** for now.

> ⚠️ Educational project. Not financial advice. Real-money trading is deliberately disabled in code.

## The strategy: 4 checkpoints

| # | Checkpoint | Rule (as code) |
|---|---|---|
| 1 | **Trend health** | 20 EMA > 50 EMA, and both sloping up |
| 2 | **First leg up** | Impulse move on above-average volume |
| 3 | **Quiet pullback** | Retrace toward the 20 EMA on drying volume |
| 4 | **Green bounce** | A green candle closing near its high confirms the entry |

**Risk rules:** max 1% of equity per trade, minimum 1:2 reward-to-risk.

## Architecture

```
moomoo OpenD (local gateway)
        │
  broker/moomoo_client.py   ← the only code that touches the moomoo SDK; paper-only safety guard
        │
  indicators.py             ← pure EMA / slope / volume maths, unit-tested offline
  scanner (step 3)          ← 4-checkpoint filter over the watchlist
  risk (step 4)             ← position size from 1% risk + stop distance
  executor (step 5)         ← entries + self-managed stop / 2R target (software OCO)
```

**Why a self-managed stop/target?** In paper trading the OpenAPI only accepts limit and market orders, so the bot watches price and closes positions itself. That also gives true one-cancels-other behaviour, which moomoo Papertrade lacks.

## Project structure

```
├── config/settings.yaml        # every setting (no secrets)
├── scripts/01_connection_test.py
├── src/ema20_algo/
│   ├── config.py               # typed + validated settings
│   ├── logger.py               # console + daily log file
│   ├── indicators.py
│   └── broker/moomoo_client.py
└── tests/                      # pytest unit tests
```

## Setup (Windows)

1. Install Python 3.10+ and [moomoo OpenD](https://www.moomoo.com/download/OpenAPI). Log in to OpenD.
2. In the project folder:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -e ".[dev]"
   ```
3. Run the tests: `pytest`
4. Run the connection test: `python scripts/01_connection_test.py`

## Roadmap

- [x] Step 1: OpenD connection, paper account discovery, safety guard
- [x] Indicator core (EMA, slope, volume ratio, trend health) with tests
- [ ] Step 2: historical daily candles → indicators
- [ ] Step 3: 4-checkpoint scanner over the watchlist
- [ ] Step 4: 1% risk position sizing + 2R targets
- [ ] Step 5: paper order execution + software OCO position manager
- [ ] Step 6: backtest + trade journal (win rate, expectancy, R-multiples)

## License

MIT
