def module_statuses() -> list[dict]:
    return [
        {
            "key": "ai_explanations",
            "label": "AI explanation coach",
            "status": "active",
            "description": "Local rule-based AI explanation layer with OpenAIProvider placeholder and strict no-hype market research guardrails.",
        },
        {
            "key": "market_overview",
            "label": "Market overview",
            "status": "active",
            "description": "Counts, latest-price coverage, provider state, and top movers.",
        },
        {
            "key": "watchlist",
            "label": "Watchlist",
            "status": "active",
            "description": "Seeded Indian and US symbols with add/remove support.",
        },
        {
            "key": "technical_analysis",
            "label": "Technical analysis",
            "status": "active",
            "description": "SMA/EMA, RSI, MACD, Bollinger Bands, ATR, volume, support/resistance, breakout and pullback analysis.",
        },
        {
            "key": "fundamental_analysis",
            "label": "Fundamental analysis",
            "status": "active",
            "description": "Growth, profitability, balance-sheet, valuation, quality, momentum, risk, and missing-data scoring.",
        },
        {
            "key": "strategy_scanner",
            "label": "Strategy scanner",
            "status": "active",
            "description": "Manual-review breakout, pullback, quality momentum, oversold bounce, and no-clear-setup detection.",
        },
        {
            "key": "opportunity_ranking",
            "label": "Opportunity ranking",
            "status": "active",
            "description": "Explainable opportunity scores combining technicals, fundamentals, strict risk, strategy fit, and validation context.",
        },
        {
            "key": "backtesting",
            "label": "Backtesting",
            "status": "active",
            "description": "Research-only historical strategy testing with next-candle execution, costs, slippage, drawdown, and anti-bias warnings.",
        },
        {
            "key": "walk_forward_validation",
            "label": "Walk-forward validation",
            "status": "active",
            "description": "Rolling train/test validation, limited parameter sensitivity checks, regime analysis, robustness scoring, and overfitting warnings.",
        },
        {
            "key": "strategy_readiness",
            "label": "Strategy readiness checker",
            "status": "active",
            "description": "Strict research suitability checklist combining data depth, backtests, walk-forward validation, sensitivity, risk/reward, and risk approval.",
        },
        {
            "key": "risk_analysis",
            "label": "Risk analysis",
            "status": "active",
            "description": "Strict final-authority watchlist gate for stop-loss, risk/reward, liquidity, volatility, trend, event, and data-quality risk.",
        },
        {
            "key": "research_journal",
            "label": "Research journal",
            "status": "active",
            "description": "Research notes, decision journaling, weekly/monthly review, mistake breakdowns, and rule-based coaching.",
        },
        {
            "key": "reports",
            "label": "Reports",
            "status": "active",
            "description": "Market, watchlist, scanner, backtest, validation, risk, journal, weekly, and monthly analytics with CSV and printable HTML output.",
        },
        {
            "key": "provider_status",
            "label": "Provider status",
            "status": "active",
            "description": "Backend-only API-key detection and provider readiness status with yfinance as the default no-key provider.",
        },
    ]
