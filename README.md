# TrueTrader

TrueTrader is a local, research-only AI market analysis dashboard for Indian and US stocks, ETFs, and supported indices. It helps maintain watchlists, refresh market data, analyze technical and fundamental evidence, scan strategies, run honest backtests, validate robustness, review risk, journal decisions, explain setups, and build reports.

It is not a trading bot. It has no live trading, no paper trading, no broker APIs, no order execution, no simulated broker, no F&O, no leverage workflow, and no guaranteed profit claims.

## Project Overview

- `backend/`: FastAPI, SQLite, SQLAlchemy, yfinance market data, analysis services, AI explanation abstraction, reports, tests.
- `frontend/`: React + Vite + TypeScript premium research dashboard with responsive pages, charts, reports, and strict warning language.
- Default provider: Yahoo Finance through `yfinance`, with no paid API key required.
- Optional lowest-cost providers: Financial Modeling Prep, Twelve Data, and Finnhub are implemented for supported read-only market research data. Alpha Vantage, ExchangeRate-API, and keyless SEC EDGAR are safe placeholders. All optional sources are disabled gracefully when keys are missing or data is unavailable.

## Fresh Setup

From the project root:

```powershell
cd 'C:\Users\Samarth Pathak\Desktop\truetrader'
copy .env.example .env
```

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\seed_data.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Frontend:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1 --port 5174
```

Open:

```text
http://127.0.0.1:5174
```

API docs:

```text
http://localhost:8000/docs
```

## One-Command Local Start

If dependencies are already installed:

```powershell
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd 'C:\Users\Samarth Pathak\Desktop\truetrader\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload"; cd 'C:\Users\Samarth Pathak\Desktop\truetrader\frontend'; npm.cmd run dev -- --host 127.0.0.1 --port 5174
```

## Add And Refresh Watchlist Data

1. Open the Watchlist page.
2. Enter a symbol such as `RELIANCE`, `TCS`, `AAPL`, `MSFT`, `SPY`, or `QQQ`.
3. Select market and asset type.
4. Add it for manual research.
5. Click the refresh icon to fetch candles, latest price, metadata, and fundamentals.

Bulk refresh seeded symbols:

```powershell
cd 'C:\Users\Samarth Pathak\Desktop\truetrader\backend'
.\.venv\Scripts\python.exe scripts\refresh_watchlist.py --timeframe daily --period 1y
```

## Run Scanner

1. Refresh watchlist data first.
2. Open Strategy Scanner.
3. Filter by market, strategy, score, risk, trend, and volume.
4. Treat all results as watchlist ideas or manual review only.
5. Use "Explain this setup" or "Why rejected" for strict AI coaching.

## Run Backtest

1. Open Backtests.
2. Choose a strategy and assumptions.
3. Keep long-only and no-leverage enabled.
4. Run the research backtest.
5. Review total return, return after costs, max drawdown, profit factor, expectancy, trade count, warnings, equity curve, and drawdown.
6. Use "Explain this backtest" for a strict coach review.

## Walk-Forward Validation

1. Open Strategy Validation.
2. Choose strategy, market, rolling windows, costs, and holding assumptions.
3. Run validation.
4. Review robustness score, windows, parameter sensitivity, regime performance, and overfitting warnings.

## Strategy Readiness

Open Strategy Readiness to check whether a strategy is suitable for research/watchlist use.

Readiness levels:

- Failed validation
- Needs more data
- Watchlist only
- Research-approved
- Strong historical performance, still not guaranteed

The checker will not mark a strategy research-approved unless data depth, trade count, positive return after costs, acceptable drawdown, walk-forward validation, parameter sensitivity, diversification, risk/reward, and risk engine approval are all acceptable.

## Reports

Open Reports to view:

- Market overview report
- Watchlist report
- Technical scanner report
- Fundamental screener report
- Strategy scanner report
- Backtest report
- Walk-forward validation report
- Risk report
- Research journal report
- Weekly review
- Monthly review

Reports include CSV export, printable HTML, charts, score distributions, drawdowns, common rejection reasons, common research mistakes, data quality warnings, and a Reality Check section.

## API Key Setup

The app works without paid API keys using `yfinance`. Optional keys are server-side only and should go in `.env`:

```dotenv
OPENAI_API_KEY=
FMP_API_KEY=
TWELVE_DATA_API_KEY=
ALPHA_VANTAGE_API_KEY=
FINNHUB_API_KEY=
EXCHANGE_RATE_API_KEY=
```

Do not add broker keys. Do not add Zerodha, Dhan, Upstox, IBKR, order-routing, or trading API credentials. The frontend never receives these keys.

Open Provider Status to see enabled/disabled state, key detected yes/no, last successful fetch, and graceful placeholder errors.

## AI Explanation Layer

The default AI provider is `LocalRuleBasedAIProvider`, which requires no paid API key. `OpenAIProvider` is a placeholder that reads `OPENAI_API_KEY` from `.env` but does not make paid API calls by default.

The AI coach is strict:

- No guaranteed profit language
- No "sure shot" language
- Never hides risk
- Mentions invalidation
- Mentions missing or incomplete data
- Prefers "watchlist idea" over "buy now"
- Explains both bullish and bearish case
- Clearly says when no good setup exists

## Tests

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

Frontend:

```powershell
cd frontend
npx.cmd tsc --noEmit
npm.cmd run build
```

## Known Limitations

- Free data may be delayed, incomplete, unavailable, or rate-limited.
- No live trading.
- No paper trading.
- No broker integration.
- No order execution.
- No F&O.
- No leverage trading.
- No guaranteed profits.
- Not financial advice.
- Backtests can fail in future markets.
- Walk-forward validation can still miss future regime changes.
- User must manually verify all outputs before making any real-world decision.

## Risk Disclaimer

TrueTrader is a research-only tool. It produces educational and analytical outputs from stored market data and rule-based logic. It does not recommend trades, place orders, simulate broker execution, promise returns, or replace professional financial advice. All ideas require manual verification, risk review, and independent judgment.
