from __future__ import annotations

from datetime import datetime, timezone
import json
from statistics import mean
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import BacktestRun, BacktestTrade, Candle, Symbol, ValidationRun
from app.services.risk import RiskEngine
from app.services.strategy_scanner import StrategyScanner


READINESS_LEVELS = [
    "Failed validation",
    "Needs more data",
    "Watchlist only",
    "Research-approved",
    "Strong historical performance, still not guaranteed",
]


def _loads(value: str | None, fallback: Any) -> Any:
    try:
        return json.loads(value or "")
    except json.JSONDecodeError:
        return fallback


class StrategyReadinessService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def check(self, strategy_name: str, market: str | None = None) -> dict:
        market = market.upper() if market else None
        backtest = self._latest_backtest(strategy_name, market)
        validation = self._latest_validation(strategy_name, market)
        data = self._data_summary(market)
        scanner_ideas = StrategyScanner(self.db).scan(market=market, strategy=strategy_name)
        risk_dashboard = RiskEngine(self.db).dashboard(market=market)

        criteria = [
            self._criterion("enough_historical_data", "Enough historical data exists", data["symbols_with_220_daily_candles"] >= max(1, min(3, data["symbol_count"]))),
            self._criterion("enough_backtest_trades", "Backtest has enough trades", self._metric(backtest, "number_of_trades") >= 20),
            self._criterion("positive_after_costs", "Return is positive after costs", self._metric(backtest, "return_after_costs") > 0),
            self._criterion("acceptable_drawdown", "Max drawdown is acceptable", 0 < self._metric(backtest, "max_drawdown") <= 25),
            self._criterion("acceptable_walk_forward", "Walk-forward result is acceptable", validation and validation.robustness_score >= 50),
            self._criterion("acceptable_parameter_sensitivity", "Parameter sensitivity is acceptable", self._sensitivity_ok(validation)),
            self._criterion("not_one_lucky_trade", "Result does not depend on one lucky trade", self._not_one_lucky_trade(backtest)),
            self._criterion("works_across_symbols_or_periods", "Works across multiple symbols or periods", self._diversified_evidence(backtest, validation)),
            self._criterion("reasonable_risk_reward", "Risk/reward is reasonable", self._reasonable_risk_reward(scanner_ideas)),
            self._criterion("risk_engine_approves", "Risk engine approves it", self._risk_approval_ok(risk_dashboard)),
        ]

        failed = [item for item in criteria if not item["passed"]]
        blocking = [item for item in failed if item["severity"] == "blocking"]
        warnings = [item for item in failed if item["severity"] == "warning"]
        level = self._level(criteria, backtest, validation, data)
        return {
            "strategy_name": strategy_name,
            "market": market,
            "readiness_level": level,
            "generated_at": datetime.now(timezone.utc),
            "checklist": criteria,
            "evidence_summary": {
                "historical_data": data,
                "latest_backtest": self._backtest_summary(backtest),
                "latest_validation": self._validation_summary(validation),
                "risk_summary": risk_dashboard.get("summary", {}),
                "scanner_ideas": len(scanner_ideas),
                "approved_scanner_ideas": sum(1 for idea in scanner_ideas if idea.get("risk_review", {}).get("approved_for_watchlist")),
                "average_risk_reward": self._avg([idea.get("risk_reward") for idea in scanner_ideas]),
            },
            "failure_reasons": [item["label"] for item in blocking],
            "warning_reasons": [item["label"] for item in warnings],
            "next_improvement_suggestions": self._suggestions(failed),
            "warning_banner": (
                "Research-only readiness. Never live trading. Never paper trading. Never broker execution. "
                "Never a guaranteed profit claim."
            ),
            "allowed_readiness_levels": READINESS_LEVELS,
        }

    def _criterion(self, key: str, label: str, passed: Any) -> dict:
        severity = "blocking" if key in {
            "enough_historical_data",
            "enough_backtest_trades",
            "positive_after_costs",
            "acceptable_drawdown",
            "acceptable_walk_forward",
            "acceptable_parameter_sensitivity",
            "risk_engine_approves",
        } else "warning"
        return {
            "key": key,
            "label": label,
            "passed": bool(passed),
            "severity": severity,
        }

    def _latest_backtest(self, strategy_name: str, market: str | None) -> BacktestRun | None:
        statement = select(BacktestRun).where(BacktestRun.strategy_name == strategy_name).order_by(BacktestRun.created_at.desc())
        if market:
            statement = statement.where(BacktestRun.market == market)
        return self.db.scalar(statement.limit(1))

    def _latest_validation(self, strategy_name: str, market: str | None) -> ValidationRun | None:
        statement = select(ValidationRun).where(ValidationRun.strategy_name == strategy_name).order_by(ValidationRun.created_at.desc())
        if market:
            statement = statement.where(ValidationRun.market == market)
        return self.db.scalar(statement.limit(1))

    def _data_summary(self, market: str | None) -> dict:
        symbol_statement = select(Symbol)
        if market:
            symbol_statement = symbol_statement.where(Symbol.market == market)
        symbols = list(self.db.scalars(symbol_statement))
        enough = 0
        max_points = 0
        for symbol in symbols:
            count = self.db.scalar(
                select(func.count(Candle.id)).where(Candle.symbol_id == symbol.id, Candle.timeframe == "daily")
            ) or 0
            max_points = max(max_points, count)
            if count >= 220:
                enough += 1
        return {
            "symbol_count": len(symbols),
            "symbols_with_220_daily_candles": enough,
            "max_daily_candles": max_points,
        }

    def _metric(self, run: BacktestRun | None, key: str) -> float:
        if run is None:
            return 0.0
        results = _loads(run.results_json, {})
        value = results.get(key)
        return float(value) if isinstance(value, (int, float)) else 0.0

    def _sensitivity_ok(self, validation: ValidationRun | None) -> bool:
        if validation is None:
            return False
        results = _loads(validation.results_json, {})
        summary = results.get("sensitivity_summary", {})
        return validation.robustness_score >= 50 and not bool(summary.get("unstable"))

    def _not_one_lucky_trade(self, run: BacktestRun | None) -> bool:
        if run is None:
            return False
        results = _loads(run.results_json, {})
        trades = list(self.db.scalars(select(BacktestTrade).where(BacktestTrade.run_id == run.id)))
        total = sum(trade.net_pnl for trade in trades)
        best = max((trade.net_pnl for trade in trades), default=0)
        return total <= 0 or best / total <= 0.45 or results.get("number_of_trades", 0) >= 40

    def _diversified_evidence(self, run: BacktestRun | None, validation: ValidationRun | None) -> bool:
        symbol_count = 0
        if run is not None:
            symbol_count = self.db.scalar(select(func.count(func.distinct(BacktestTrade.symbol))).where(BacktestTrade.run_id == run.id)) or 0
        validation_windows = 0
        if validation is not None:
            results = _loads(validation.results_json, {})
            validation_windows = len(results.get("walk_forward_results", []))
        return symbol_count >= 2 or validation_windows >= 3

    def _reasonable_risk_reward(self, ideas: list[dict]) -> bool:
        values = [idea.get("risk_reward") for idea in ideas if isinstance(idea.get("risk_reward"), (int, float))]
        return bool(values) and mean(values) >= 1.5

    def _risk_approval_ok(self, risk_dashboard: dict) -> bool:
        summary = risk_dashboard.get("summary", {})
        reviewed = int(summary.get("reviewed", 0) or 0)
        approved = int(summary.get("approved", 0) or 0)
        high_or_avoid = int(summary.get("high_or_avoid", 0) or 0)
        return reviewed > 0 and approved >= max(1, reviewed // 2) and high_or_avoid < reviewed

    def _level(self, criteria: list[dict], backtest: BacktestRun | None, validation: ValidationRun | None, data: dict) -> str:
        passed = {item["key"]: item["passed"] for item in criteria}
        if not passed["enough_historical_data"] or backtest is None or validation is None:
            return "Needs more data"
        if not passed["acceptable_walk_forward"] or not passed["positive_after_costs"]:
            return "Failed validation"
        if all(passed.values()):
            robustness = validation.robustness_score if validation else 0
            if robustness >= 82 and self._metric(backtest, "number_of_trades") >= 40 and self._metric(backtest, "max_drawdown") <= 18:
                return "Strong historical performance, still not guaranteed"
            return "Research-approved"
        if passed["positive_after_costs"] and passed["acceptable_drawdown"]:
            return "Watchlist only"
        return "Failed validation"

    def _backtest_summary(self, run: BacktestRun | None) -> dict:
        if run is None:
            return {"available": False}
        results = _loads(run.results_json, {})
        return {
            "available": True,
            "id": run.id,
            "created_at": run.created_at,
            "total_return": results.get("total_return"),
            "return_after_costs": results.get("return_after_costs"),
            "max_drawdown": results.get("max_drawdown"),
            "number_of_trades": results.get("number_of_trades"),
            "profit_factor": results.get("profit_factor"),
            "expectancy": results.get("expectancy"),
            "warnings": _loads(run.warnings_json, []),
        }

    def _validation_summary(self, run: ValidationRun | None) -> dict:
        if run is None:
            return {"available": False}
        results = _loads(run.results_json, {})
        return {
            "available": True,
            "id": run.id,
            "created_at": run.created_at,
            "robustness_score": run.robustness_score,
            "strategy_status": run.status,
            "sensitivity_summary": results.get("sensitivity_summary", {}),
            "overfitting_warnings": _loads(run.warnings_json, []),
        }

    def _avg(self, values: list[Any]) -> float | None:
        clean = [float(value) for value in values if isinstance(value, (int, float))]
        return round(mean(clean), 2) if clean else None

    def _suggestions(self, failed: list[dict]) -> list[str]:
        suggestion_map = {
            "enough_historical_data": "Refresh more daily history for the watchlist before trusting the strategy.",
            "enough_backtest_trades": "Run a broader backtest or widen the symbol universe until trade count is meaningful.",
            "positive_after_costs": "Reduce fee/slippage assumptions only if realistic; otherwise reject the strategy.",
            "acceptable_drawdown": "Tighten risk controls or reject the setup if drawdown stays high.",
            "acceptable_walk_forward": "Run walk-forward validation and require acceptable out-of-sample windows.",
            "acceptable_parameter_sensitivity": "Avoid parameter sets that only work in a narrow range.",
            "not_one_lucky_trade": "Check whether one trade contributes most of the return and rerun without it.",
            "works_across_symbols_or_periods": "Test across more symbols or multiple time windows.",
            "reasonable_risk_reward": "Improve entry, stop, or target logic until risk/reward is reasonable.",
            "risk_engine_approves": "Resolve risk engine rejection reasons before upgrading readiness.",
        }
        return [suggestion_map[item["key"]] for item in failed if item["key"] in suggestion_map]
