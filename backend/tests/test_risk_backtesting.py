from datetime import date, timedelta

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Candle, Symbol
from app.services.backtesting import BacktestConfig, BacktestEngine
from app.services.risk import RiskEngine
from app.services.technical import TechnicalAnalyzer


def make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return SessionLocal()


def add_symbol_with_trend(db):
    symbol = Symbol(ticker="TEST", market="US", asset_type="stock", provider_symbol="TEST", currency="USD")
    db.add(symbol)
    db.flush()
    start = date(2025, 1, 1)
    for index in range(230):
        close = 100 + index * 0.25
        db.add(
            Candle(
                symbol_id=symbol.id,
                timeframe="daily",
                date=start + timedelta(days=index),
                open=close - 0.3,
                high=close + 0.7,
                low=close - 0.7,
                close=close,
                adjusted_close=close,
                volume=1_000_000,
                provider="test",
            )
        )
    db.commit()
    return symbol


def test_risk_engine_rejects_low_risk_reward():
    db = make_session()
    symbol = add_symbol_with_trend(db)
    technical = TechnicalAnalyzer(db).analyze_symbol(symbol)
    idea = {
        "symbol": symbol.ticker,
        "market": symbol.market,
        "strategy_name": "Trend Pullback Watchlist",
        "stop_loss_zone": "100.00 to 101.00",
        "risk_reward": 1.2,
        "invalidation_condition": "Invalid below support.",
        "risk_label": "manual review",
        "final_category": "swing watchlist",
        "bearish_risks": [],
    }

    review = RiskEngine(db).review_idea(idea, technical=technical, symbol=symbol)
    assert review["rejected_for_watchlist"] is True
    assert any("Risk/reward" in reason for reason in review["rejection_reasons"])
    db.close()


def test_backtest_stop_loss_hit_is_recorded():
    frame = pd.DataFrame(
        {
            "date": [date(2026, 1, 1), date(2026, 1, 2)],
            "high": [105.0, 106.0],
            "low": [99.0, 94.0],
            "close": [104.0, 95.0],
        }
    )
    engine = BacktestEngine(make_session())
    exit_index, exit_price, reason = engine._find_exit(frame, 0, stop=98.0, target=110.0, max_holding_days=1)
    assert exit_index == 1
    assert exit_price == 98.0
    assert reason == "stop_loss"


def test_backtest_target_hit_is_recorded():
    frame = pd.DataFrame(
        {
            "date": [date(2026, 1, 1), date(2026, 1, 2)],
            "high": [105.0, 112.0],
            "low": [100.0, 101.0],
            "close": [104.0, 111.0],
        }
    )
    engine = BacktestEngine(make_session())
    exit_index, exit_price, reason = engine._find_exit(frame, 0, stop=98.0, target=110.0, max_holding_days=1)
    assert exit_index == 1
    assert exit_price == 110.0
    assert reason == "target"


def test_backtest_uses_next_candle_execution_no_lookahead():
    db = make_session()
    symbol = add_breakout_symbol(db)
    engine = BacktestEngine(db)
    frame = engine._frame(symbol, BacktestConfig(strategy_name="Swing Breakout Watchlist", symbol_universe=["TEST"]))

    trades = engine._simulate_symbol(symbol, frame, BacktestConfig(strategy_name="Swing Breakout Watchlist"))
    assert trades
    assert trades[0]["entry_date"] > trades[0]["signal_date"]
    db.close()


def test_costs_and_slippage_reduce_backtest_results():
    db = make_session()
    symbol = add_breakout_symbol(db)
    engine = BacktestEngine(db)
    frame = engine._frame(symbol, BacktestConfig(strategy_name="Swing Breakout Watchlist", symbol_universe=["TEST"]))
    no_cost = engine._simulate_symbol(
        symbol,
        frame,
        BacktestConfig(strategy_name="Swing Breakout Watchlist", brokerage_estimate=0, slippage_bps=0, fees_taxes_bps=0),
    )[0]
    with_cost = engine._simulate_symbol(
        symbol,
        frame,
        BacktestConfig(strategy_name="Swing Breakout Watchlist", brokerage_estimate=20, slippage_bps=20, fees_taxes_bps=10),
    )[0]
    assert with_cost["net_pnl"] < no_cost["net_pnl"]
    db.close()


def test_backtest_position_sizing_respects_fixed_size_and_risk_budget():
    engine = BacktestEngine(make_session())
    config = BacktestConfig(initial_capital=100_000, fixed_position_size=10_000, risk_per_trade_pct=1)
    quantity = engine.position_size(config, entry_price=100, stop_price=90)
    assert quantity == 100
    smaller_quantity = engine.position_size(config, entry_price=100, stop_price=50)
    assert smaller_quantity == 20


def add_breakout_symbol(db):
    symbol = Symbol(ticker="TEST", market="US", asset_type="stock", provider_symbol="TEST", currency="USD")
    db.add(symbol)
    db.flush()
    start = date(2025, 1, 1)
    for index in range(230):
        close = 100 + index * 0.05
        volume = 1_000_000
        if index == 205:
            close = 125
            volume = 2_000_000
        if index == 206:
            close = 126
        db.add(
            Candle(
                symbol_id=symbol.id,
                timeframe="daily",
                date=start + timedelta(days=index),
                open=close - 0.2,
                high=close + 0.5,
                low=close - 0.5,
                close=close,
                adjusted_close=close,
                volume=volume,
                provider="test",
            )
        )
    db.commit()
    return symbol
