from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
import json
from math import isfinite

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import BacktestRun, BacktestTrade, Candle, Symbol, Watchlist, WatchlistItem


@dataclass
class BacktestConfig:
    strategy_name: str = "Swing Breakout Watchlist"
    initial_capital: float = 100_000.0
    fixed_position_size: float = 10_000.0
    risk_per_trade_pct: float = 1.0
    brokerage_estimate: float = 20.0
    slippage_bps: float = 5.0
    fees_taxes_bps: float = 0.0
    start_date: date | None = None
    end_date: date | None = None
    market: str | None = None
    symbol_universe: list[str] = field(default_factory=list)
    benchmark_symbol: str | None = None
    long_only: bool = True
    no_leverage: bool = True
    max_holding_days: int = 20


class BacktestEngine:
    def __init__(self, db: Session) -> None:
        self.db = db

    def run(self, config: BacktestConfig) -> dict:
        if not config.long_only or not config.no_leverage:
            raise ValueError("Backtesting supports long-only and no-leverage mode only.")

        symbols = self._symbols(config)
        warnings = [
            "Research-only backtest. No live trading, no paper trading, and no order placement.",
            "Survivorship bias warning: local watchlists may not represent the historical investable universe.",
            "Future data leakage prevention: signals use only data available at the signal candle and execute on the next candle.",
        ]
        all_trades: list[dict] = []
        equity_points = [{"date": None, "equity": config.initial_capital}]
        capital = config.initial_capital
        buy_hold_returns: list[float] = []

        for symbol in symbols:
            frame = self._frame(symbol, config)
            if len(frame) < 220:
                warnings.append(f"{symbol.ticker}: insufficient data for robust backtest.")
                continue
            buy_hold_returns.append(self._buy_hold_return(frame))
            trades = self._simulate_symbol(symbol, frame, config)
            for trade in trades:
                capital += trade["net_pnl"]
                trade["equity_after_trade"] = round(capital, 2)
                equity_points.append({"date": trade["exit_date"], "equity": round(capital, 2)})
            all_trades.extend(trades)

        results = self._metrics(config, all_trades, equity_points, buy_hold_returns)
        warnings.extend(self._result_warnings(results, all_trades))
        run_row = BacktestRun(
            name=f"{config.strategy_name} research backtest",
            strategy_name=config.strategy_name,
            market=config.market.upper() if config.market else None,
            start_date=config.start_date,
            end_date=config.end_date,
            parameters_json=json.dumps(asdict(config), default=str),
            results_json=json.dumps({**results, "equity_curve": equity_points}, default=str),
            warnings_json=json.dumps(warnings),
            status="completed",
        )
        self.db.add(run_row)
        self.db.flush()
        for trade in all_trades:
            self.db.add(
                BacktestTrade(
                    run_id=run_row.id,
                    symbol=trade["symbol"],
                    market=trade["market"],
                    entry_date=trade["entry_date"],
                    exit_date=trade["exit_date"],
                    entry_price=trade["entry_price"],
                    exit_price=trade["exit_price"],
                    quantity=trade["quantity"],
                    gross_pnl=trade["gross_pnl"],
                    net_pnl=trade["net_pnl"],
                    return_pct=trade["return_pct"],
                    holding_period_days=trade["holding_period_days"],
                    exit_reason=trade["exit_reason"],
                    costs=trade["costs"],
                )
            )
        self.db.commit()
        self.db.refresh(run_row)
        return self.read_run(run_row.id)

    def read_run(self, run_id: int) -> dict:
        run = self.db.get(BacktestRun, run_id)
        if run is None:
            raise ValueError("Backtest run not found.")
        trades = list(self.db.scalars(select(BacktestTrade).where(BacktestTrade.run_id == run.id).order_by(BacktestTrade.entry_date)))
        return {
            "id": run.id,
            "name": run.name,
            "strategy_name": run.strategy_name,
            "market": run.market,
            "start_date": run.start_date,
            "end_date": run.end_date,
            "parameters": json.loads(run.parameters_json or "{}"),
            "results": json.loads(run.results_json or "{}"),
            "warnings": json.loads(run.warnings_json or "[]"),
            "status": run.status,
            "created_at": run.created_at,
            "trades": [
                {
                    "symbol": trade.symbol,
                    "market": trade.market,
                    "entry_date": trade.entry_date,
                    "exit_date": trade.exit_date,
                    "entry_price": trade.entry_price,
                    "exit_price": trade.exit_price,
                    "quantity": trade.quantity,
                    "gross_pnl": trade.gross_pnl,
                    "net_pnl": trade.net_pnl,
                    "return_pct": trade.return_pct,
                    "holding_period_days": trade.holding_period_days,
                    "exit_reason": trade.exit_reason,
                    "costs": trade.costs,
                }
                for trade in trades
            ],
        }

    def list_runs(self) -> list[dict]:
        runs = list(self.db.scalars(select(BacktestRun).order_by(BacktestRun.created_at.desc()).limit(50)))
        return [
            {
                "id": run.id,
                "name": run.name,
                "strategy_name": run.strategy_name,
                "market": run.market,
                "created_at": run.created_at,
                "status": run.status,
                "results": json.loads(run.results_json or "{}"),
                "warnings": json.loads(run.warnings_json or "[]"),
            }
            for run in runs
        ]

    def _symbols(self, config: BacktestConfig) -> list[Symbol]:
        statement = select(Symbol)
        if config.symbol_universe:
            statement = statement.where(Symbol.ticker.in_([symbol.upper() for symbol in config.symbol_universe]))
        else:
            watchlist = self.db.scalar(select(Watchlist).where(Watchlist.name == "Core Watchlist"))
            if watchlist:
                statement = statement.join(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist.id)
        if config.market:
            statement = statement.where(Symbol.market == config.market.upper())
        return list(self.db.scalars(statement.order_by(Symbol.market, Symbol.ticker)))

    def _frame(self, symbol: Symbol, config: BacktestConfig) -> pd.DataFrame:
        statement = select(Candle).where(Candle.symbol_id == symbol.id, Candle.timeframe == "daily").order_by(Candle.date.asc())
        if config.start_date:
            statement = statement.where(Candle.date >= config.start_date)
        if config.end_date:
            statement = statement.where(Candle.date <= config.end_date)
        candles = list(self.db.scalars(statement))
        frame = pd.DataFrame(
            {
                "date": [c.date for c in candles],
                "open": [c.open for c in candles],
                "high": [c.high for c in candles],
                "low": [c.low for c in candles],
                "close": [c.adjusted_close or c.close for c in candles],
                "volume": [c.volume for c in candles],
            }
        ).dropna(subset=["open", "high", "low", "close"])
        if frame.empty:
            return frame
        return self._indicators(frame.reset_index(drop=True))

    def _indicators(self, frame: pd.DataFrame) -> pd.DataFrame:
        frame["sma20"] = frame["close"].rolling(20).mean()
        frame["sma50"] = frame["close"].rolling(50).mean()
        frame["sma200"] = frame["close"].rolling(200).mean()
        frame["ema20"] = frame["close"].ewm(span=20, adjust=False).mean()
        frame["vol20"] = frame["volume"].rolling(20).mean()
        delta = frame["close"].diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = -delta.clip(upper=0).rolling(14).mean()
        rs = gain / loss.replace(0, pd.NA)
        frame["rsi14"] = 100 - (100 / (1 + rs))
        previous_close = frame["close"].shift(1)
        true_range = pd.concat(
            [
                frame["high"] - frame["low"],
                (frame["high"] - previous_close).abs(),
                (frame["low"] - previous_close).abs(),
            ],
            axis=1,
        ).max(axis=1)
        frame["atr14"] = true_range.rolling(14).mean()
        frame["resistance20"] = frame["high"].shift(1).rolling(20).max()
        frame["support20"] = frame["low"].shift(1).rolling(20).min()
        return frame

    def _simulate_symbol(self, symbol: Symbol, frame: pd.DataFrame, config: BacktestConfig) -> list[dict]:
        trades: list[dict] = []
        index = 200
        while index < len(frame) - 2:
            if not self._signal(frame, index, config.strategy_name):
                index += 1
                continue
            entry_index = index + 1
            entry_raw = float(frame.iloc[entry_index]["open"])
            atr = float(frame.iloc[index]["atr14"])
            support = float(frame.iloc[index]["support20"]) if pd.notna(frame.iloc[index]["support20"]) else float(frame.iloc[index]["close"] - atr * 1.6)
            stop = min(support, float(frame.iloc[index]["close"] - atr * 1.2))
            target = entry_raw + max(atr * 2.0, (entry_raw - stop) * 2.0)
            if stop >= entry_raw or not all(isfinite(v) for v in (entry_raw, stop, target, atr)):
                index += 1
                continue
            entry_price = entry_raw * (1 + config.slippage_bps / 10_000)
            quantity = self.position_size(config, entry_price, stop)
            if quantity <= 0:
                index += 1
                continue
            exit_index, exit_price_raw, reason = self._find_exit(frame, entry_index, stop, target, config.max_holding_days)
            exit_price = exit_price_raw * (1 - config.slippage_bps / 10_000)
            gross_pnl = (exit_price - entry_price) * quantity
            notional = entry_price * quantity + exit_price * quantity
            costs = config.brokerage_estimate * 2 + notional * (config.fees_taxes_bps / 10_000)
            net_pnl = gross_pnl - costs
            trades.append(
                {
                    "symbol": symbol.ticker,
                    "market": symbol.market,
                    "entry_date": frame.iloc[entry_index]["date"],
                    "exit_date": frame.iloc[exit_index]["date"],
                    "entry_price": round(entry_price, 4),
                    "exit_price": round(exit_price, 4),
                    "quantity": round(quantity, 4),
                    "gross_pnl": round(gross_pnl, 2),
                    "net_pnl": round(net_pnl, 2),
                    "return_pct": round((net_pnl / (entry_price * quantity)) * 100, 2),
                    "holding_period_days": int(exit_index - entry_index),
                    "exit_reason": reason,
                    "costs": round(costs, 2),
                    "signal_date": frame.iloc[index]["date"],
                }
            )
            index = exit_index + 1
        return trades

    def _signal(self, frame: pd.DataFrame, index: int, strategy_name: str) -> bool:
        row = frame.iloc[index]
        if any(pd.isna(row.get(key)) for key in ("sma50", "sma200", "atr14", "vol20")):
            return False
        close = float(row["close"])
        if strategy_name == "Swing Breakout Watchlist":
            return (
                close > float(row["resistance20"])
                and float(row["volume"]) > float(row["vol20"]) * 1.5
                and close > float(row["sma50"])
                and close > float(row["sma200"])
            )
        if strategy_name == "Trend Pullback Watchlist":
            near_ema = abs(close - float(row["ema20"])) / close <= 0.025
            near_sma50 = abs(close - float(row["sma50"])) / close <= 0.025
            return close > float(row["sma50"]) > float(row["sma200"]) and (near_ema or near_sma50) and float(row["rsi14"]) < 70
        if strategy_name == "Long-Term Quality Momentum Watchlist":
            return close > float(row["sma200"]) and float(row["sma50"]) > float(row["sma200"]) and close >= frame["close"].iloc[index - 60 : index + 1].max() * 0.9
        if strategy_name == "Oversold Bounce Watchlist":
            near_support = abs(close - float(row["support20"])) / close <= 0.025
            return near_support and 28 <= float(row["rsi14"]) <= 42 and close > float(row["sma200"]) * 0.95
        return False

    def _find_exit(self, frame: pd.DataFrame, entry_index: int, stop: float, target: float, max_holding_days: int) -> tuple[int, float, str]:
        last_index = min(len(frame) - 1, entry_index + max_holding_days)
        for idx in range(entry_index, last_index + 1):
            row = frame.iloc[idx]
            # Conservative same-candle ambiguity: assume stop before target when both are touched.
            if float(row["low"]) <= stop:
                return idx, stop, "stop_loss"
            if float(row["high"]) >= target:
                return idx, target, "target"
        return last_index, float(frame.iloc[last_index]["close"]), "time_exit"

    def position_size(self, config: BacktestConfig, entry_price: float, stop_price: float) -> float:
        risk_per_share = entry_price - stop_price
        if risk_per_share <= 0:
            return 0.0
        risk_budget = config.initial_capital * (config.risk_per_trade_pct / 100)
        risk_based_qty = risk_budget / risk_per_share
        fixed_qty = config.fixed_position_size / entry_price
        return max(0.0, min(risk_based_qty, fixed_qty))

    def _metrics(self, config: BacktestConfig, trades: list[dict], equity_points: list[dict], buy_hold_returns: list[float]) -> dict:
        final_equity = equity_points[-1]["equity"] if equity_points else config.initial_capital
        total_return = (final_equity - config.initial_capital) / config.initial_capital * 100
        wins = [t for t in trades if t["net_pnl"] > 0]
        losses = [t for t in trades if t["net_pnl"] <= 0]
        gross_profit = sum(t["net_pnl"] for t in wins)
        gross_loss = abs(sum(t["net_pnl"] for t in losses))
        max_drawdown = self._max_drawdown([point["equity"] for point in equity_points])
        days = self._duration_days(trades)
        cagr = ((final_equity / config.initial_capital) ** (365 / days) - 1) * 100 if days > 0 and final_equity > 0 else 0
        best = max((t["net_pnl"] for t in trades), default=0)
        worst = min((t["net_pnl"] for t in trades), default=0)
        return_before_costs = sum(t["gross_pnl"] for t in trades)
        return_after_costs = sum(t["net_pnl"] for t in trades)
        return {
            "total_return": round(total_return, 2),
            "cagr": round(cagr, 2),
            "max_drawdown": round(max_drawdown, 2),
            "win_rate": round(len(wins) / len(trades) * 100, 2) if trades else 0,
            "average_win": round(gross_profit / len(wins), 2) if wins else 0,
            "average_loss": round(-gross_loss / len(losses), 2) if losses else 0,
            "profit_factor": round(gross_profit / gross_loss, 2) if gross_loss else 0,
            "expectancy": round(sum(t["net_pnl"] for t in trades) / len(trades), 2) if trades else 0,
            "number_of_trades": len(trades),
            "average_holding_period": round(sum(t["holding_period_days"] for t in trades) / len(trades), 2) if trades else 0,
            "best_trade": round(best, 2),
            "worst_trade": round(worst, 2),
            "consecutive_losses": self._consecutive_losses(trades),
            "exposure_time": round(sum(t["holding_period_days"] for t in trades) / max(days, 1) * 100, 2) if trades else 0,
            "return_before_costs": round(return_before_costs, 2),
            "return_after_costs": round(return_after_costs, 2),
            "buy_and_hold_return": round(sum(buy_hold_returns) / len(buy_hold_returns), 2) if buy_hold_returns else 0,
            "benchmark_return": None,
            "comparison_against_buy_and_hold": round(total_return - (sum(buy_hold_returns) / len(buy_hold_returns)), 2) if buy_hold_returns else None,
        }

    def _duration_days(self, trades: list[dict]) -> int:
        if not trades:
            return 0
        return max(1, (max(t["exit_date"] for t in trades) - min(t["entry_date"] for t in trades)).days)

    def _max_drawdown(self, equity_values: list[float]) -> float:
        peak = equity_values[0] if equity_values else 0
        max_dd = 0.0
        for value in equity_values:
            peak = max(peak, value)
            if peak:
                max_dd = min(max_dd, (value - peak) / peak * 100)
        return abs(max_dd)

    def _consecutive_losses(self, trades: list[dict]) -> int:
        longest = current = 0
        for trade in trades:
            if trade["net_pnl"] <= 0:
                current += 1
                longest = max(longest, current)
            else:
                current = 0
        return longest

    def _buy_hold_return(self, frame: pd.DataFrame) -> float:
        first = float(frame.iloc[0]["close"])
        last = float(frame.iloc[-1]["close"])
        return (last - first) / first * 100 if first else 0.0

    def _result_warnings(self, results: dict, trades: list[dict]) -> list[str]:
        warnings: list[str] = []
        if results["number_of_trades"] < 20:
            warnings.append("Sample size is too small for confidence.")
        if results["max_drawdown"] > 25:
            warnings.append("Drawdown is too high for many swing systems.")
        if trades:
            best = max(t["net_pnl"] for t in trades)
            total = sum(t["net_pnl"] for t in trades)
            if total > 0 and best / total > 0.5:
                warnings.append("One lucky trade creates most of the profit.")
        if results["return_before_costs"] > results["return_after_costs"]:
            warnings.append("Costs and slippage were included and reduced returns.")
        return warnings
