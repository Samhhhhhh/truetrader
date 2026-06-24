from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from datetime import date
import json
from statistics import mean, pstdev

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.disclaimer import NOT_FINANCIAL_ADVICE
from app.db.models import Candle, Symbol, ValidationRun
from app.services.backtesting import BacktestConfig, BacktestEngine
from app.services.technical import clamp


@dataclass
class WalkForwardWindow:
    train_start: date
    train_end: date
    test_start: date
    test_end: date


@dataclass
class ValidationConfig(BacktestConfig):
    train_years: int = 4
    test_years: int = 1
    rolling_windows: int = 3
    windows: list[WalkForwardWindow] = field(default_factory=list)


class StrategyValidationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.engine = BacktestEngine(db)

    def validate(self, config: ValidationConfig) -> dict:
        if not config.long_only or not config.no_leverage:
            raise ValueError("Validation supports long-only and no-leverage research only.")

        symbols = self.engine._symbols(config)
        windows = config.windows or self._rolling_windows(symbols, config)
        if not windows:
            windows = self._example_windows()

        walk_forward_results = []
        regime_rows = []
        warnings = [
            "Research-only validation. It is not live trading, paper trading, or a guarantee of future returns.",
            "Walk-forward tests select limited parameters on the train period and report out-of-sample test results.",
            "Survivorship bias remains possible when the local watchlist is used as the symbol universe.",
        ]

        for window in windows:
            selected = self._select_parameters(config, window)
            test_config = replace(
                config,
                risk_per_trade_pct=selected["risk_per_trade_pct"],
                max_holding_days=int(selected["max_holding_days"]),
                start_date=window.test_start,
                end_date=window.test_end,
            )
            evaluated = self._evaluate(test_config, symbols)
            regime = self._regime(symbols, test_config)
            regime_rows.append(
                {
                    "window": f"{window.test_start.year}",
                    "regime": regime["regime"],
                    "volatility_regime": regime["volatility_regime"],
                    "return_after_costs": evaluated["metrics"]["return_after_costs"],
                    "total_return": evaluated["metrics"]["total_return"],
                    "max_drawdown": evaluated["metrics"]["max_drawdown"],
                    "expectancy": evaluated["metrics"]["expectancy"],
                    "number_of_trades": evaluated["metrics"]["number_of_trades"],
                }
            )
            walk_forward_results.append(
                {
                    "train_period": f"{window.train_start} to {window.train_end}",
                    "test_period": f"{window.test_start} to {window.test_end}",
                    "selected_parameters": selected,
                    "test_metrics": evaluated["metrics"],
                    "warnings": evaluated["warnings"],
                    "market_regime": regime,
                }
            )

        sensitivity = self._parameter_sensitivity(config, symbols)
        warnings.extend(self._validation_warnings(walk_forward_results, sensitivity))
        robustness = self._robustness_score(walk_forward_results, sensitivity)
        status = self._status(robustness, warnings, walk_forward_results)
        payload = {
            "strategy_name": config.strategy_name,
            "market": config.market.upper() if config.market else None,
            "walk_forward_results": walk_forward_results,
            "regime_performance": regime_rows,
            "parameter_sensitivity": sensitivity["rows"],
            "sensitivity_summary": sensitivity["summary"],
            "robustness_score": robustness,
            "strategy_status": status,
            "overfitting_warnings": warnings,
            "not_financial_advice_disclaimer": NOT_FINANCIAL_ADVICE,
        }
        run = ValidationRun(
            strategy_name=config.strategy_name,
            market=config.market.upper() if config.market else None,
            parameters_json=json.dumps(asdict(config), default=str),
            results_json=json.dumps(payload, default=str),
            warnings_json=json.dumps(warnings),
            robustness_score=robustness,
            status=status,
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return {"id": run.id, "created_at": run.created_at, **payload}

    def latest(self) -> list[dict]:
        runs = list(self.db.scalars(select(ValidationRun).order_by(ValidationRun.created_at.desc()).limit(20)))
        return [
            {
                "id": run.id,
                "strategy_name": run.strategy_name,
                "market": run.market,
                "robustness_score": run.robustness_score,
                "strategy_status": run.status,
                "created_at": run.created_at,
                "overfitting_warnings": json.loads(run.warnings_json or "[]"),
            }
            for run in runs
        ]

    def _evaluate(self, config: BacktestConfig, symbols: list[Symbol]) -> dict:
        warnings = []
        all_results = []
        equity_points = [{"date": None, "equity": config.initial_capital}]
        capital = config.initial_capital
        buy_hold_returns = []
        for symbol in symbols:
            frame = self.engine._frame(symbol, config)
            if len(frame) < 220:
                warnings.append(f"{symbol.ticker}: insufficient data for this validation window.")
                continue
            buy_hold_returns.append(self.engine._buy_hold_return(frame))
            results = self.engine._simulate_symbol(symbol, frame, config)
            for result in results:
                capital += result["net_pnl"]
                result["equity_after_trade"] = round(capital, 2)
                equity_points.append({"date": result["exit_date"], "equity": round(capital, 2)})
            all_results.extend(results)
        metrics = self.engine._metrics(config, all_results, equity_points, buy_hold_returns)
        warnings.extend(self.engine._result_warnings(metrics, all_results))
        return {"metrics": metrics, "results": all_results, "warnings": warnings}

    def _select_parameters(self, config: ValidationConfig, window: WalkForwardWindow) -> dict:
        candidates = []
        for risk in self._risk_values(config.risk_per_trade_pct):
            for hold in self._holding_values(config.max_holding_days):
                trial = replace(config, risk_per_trade_pct=risk, max_holding_days=hold, start_date=window.train_start, end_date=window.train_end)
                evaluated = self._evaluate(trial, self.engine._symbols(trial))["metrics"]
                penalty = max(0, evaluated["max_drawdown"] - 25) * 2
                score = evaluated["expectancy"] + evaluated["total_return"] * 4 - penalty
                candidates.append({"risk_per_trade_pct": risk, "max_holding_days": hold, "selection_score": round(score, 2), "train_metrics": evaluated})
        usable = [item for item in candidates if item["train_metrics"]["number_of_trades"] >= 3] or candidates
        best = max(usable, key=lambda item: item["selection_score"], default=None)
        if not best:
            return {"risk_per_trade_pct": config.risk_per_trade_pct, "max_holding_days": config.max_holding_days, "selection_score": 0}
        return best

    def _parameter_sensitivity(self, config: ValidationConfig, symbols: list[Symbol]) -> dict:
        rows = []
        base_start, base_end = self._available_range(symbols)
        if base_start and base_end:
            test_config = replace(config, start_date=base_start, end_date=base_end)
        else:
            test_config = config
        for risk in self._risk_values(config.risk_per_trade_pct):
            evaluated = self._evaluate(replace(test_config, risk_per_trade_pct=risk), symbols)["metrics"]
            rows.append({"parameter": "risk_per_trade_pct", "value": risk, **self._sensitivity_metrics(evaluated)})
        for hold in self._holding_values(config.max_holding_days):
            evaluated = self._evaluate(replace(test_config, max_holding_days=hold), symbols)["metrics"]
            rows.append({"parameter": "max_holding_days", "value": hold, **self._sensitivity_metrics(evaluated)})
        returns = [row["total_return"] for row in rows]
        expectancies = [row["expectancy"] for row in rows]
        unstable = bool(
            rows
            and (
                (max(returns) - min(returns) > 30)
                or (min(expectancies) < 0 < max(expectancies))
                or (max(row["max_drawdown"] for row in rows) > 35)
            )
        )
        summary = {
            "unstable": unstable,
            "return_range": round(max(returns) - min(returns), 2) if returns else 0,
            "expectancy_range": round(max(expectancies) - min(expectancies), 2) if expectancies else 0,
            "message": "Parameter sensitivity is unstable." if unstable else "Parameter sensitivity is acceptable in this limited range.",
        }
        return {"rows": rows, "summary": summary}

    def _sensitivity_metrics(self, metrics: dict) -> dict:
        return {
            "total_return": metrics["total_return"],
            "expectancy": metrics["expectancy"],
            "max_drawdown": metrics["max_drawdown"],
            "number_of_trades": metrics["number_of_trades"],
        }

    def _robustness_score(self, walk_forward_results: list[dict], sensitivity: dict) -> float:
        if not walk_forward_results:
            return 0.0
        metrics = [row["test_metrics"] for row in walk_forward_results]
        profitable = sum(item["return_after_costs"] > 0 for item in metrics) / len(metrics)
        expectancy = sum(item["expectancy"] > 0 for item in metrics) / len(metrics)
        drawdown = mean(max(0, 100 - item["max_drawdown"] * 3) for item in metrics)
        sample = min(100, sum(item["number_of_trades"] for item in metrics) * 4)
        period_consistency = max(0, 100 - (pstdev([item["total_return"] for item in metrics]) if len(metrics) > 1 else 0))
        sensitivity_score = 35 if sensitivity["summary"]["unstable"] else 85
        score = (
            profitable * 22
            + expectancy * 18
            + drawdown * 0.18
            + sample * 0.14
            + period_consistency * 0.14
            + sensitivity_score * 0.14
        )
        return round(clamp(score), 1)

    def _validation_warnings(self, rows: list[dict], sensitivity: dict) -> list[str]:
        warnings = []
        if len(rows) < 3:
            warnings.append("Fewer than three walk-forward windows were available; confidence is limited.")
        trades = sum(row["test_metrics"]["number_of_trades"] for row in rows)
        if trades < 30:
            warnings.append("Sample size is small across out-of-sample windows.")
        if any(row["test_metrics"]["expectancy"] <= 0 for row in rows):
            warnings.append("At least one out-of-sample window has non-positive expectancy.")
        if any(row["test_metrics"]["max_drawdown"] > 25 for row in rows):
            warnings.append("One or more windows have high drawdown.")
        if sensitivity["summary"]["unstable"]:
            warnings.append("Small parameter changes materially damage results; overfitting risk is elevated.")
        return warnings

    def _status(self, score: float, warnings: list[str], rows: list[dict]) -> str:
        if score < 35 or not rows:
            return "failed validation"
        if score < 50:
            return "needs more testing"
        if score < 65:
            return "watchlist use only"
        if score < 82:
            return "research-approved"
        return "strong historical performance but not guaranteed"

    def _regime(self, symbols: list[Symbol], config: BacktestConfig) -> dict:
        returns = []
        volatilities = []
        for symbol in symbols:
            frame = self.engine._frame(symbol, config)
            if len(frame) < 30:
                continue
            returns.append(self.engine._buy_hold_return(frame))
            daily = frame["close"].pct_change().dropna()
            if not daily.empty:
                volatilities.append(float(daily.std() * (252**0.5) * 100))
        avg_return = mean(returns) if returns else 0.0
        avg_vol = mean(volatilities) if volatilities else 0.0
        if avg_return > 10:
            regime = "bull market"
        elif avg_return < -10:
            regime = "bear market"
        else:
            regime = "sideways market"
        volatility_regime = "high volatility" if avg_vol >= 25 else "low volatility"
        return {"regime": regime, "volatility_regime": volatility_regime, "average_market_return": round(avg_return, 2), "annualized_volatility": round(avg_vol, 2)}

    def _rolling_windows(self, symbols: list[Symbol], config: ValidationConfig) -> list[WalkForwardWindow]:
        start, end = self._available_range(symbols)
        if not start or not end:
            return []
        years = list(range(start.year, end.year + 1))
        windows = []
        test_years = years[config.train_years : config.train_years + config.rolling_windows + 2]
        for test_year in test_years:
            train_start = date(test_year - config.train_years, 1, 1)
            train_end = date(test_year - 1, 12, 31)
            test_start = date(test_year, 1, 1)
            test_end = date(test_year + config.test_years - 1, 12, 31)
            if train_start >= start and test_end <= end:
                windows.append(WalkForwardWindow(train_start, train_end, test_start, test_end))
        return windows[-config.rolling_windows :]

    def _available_range(self, symbols: list[Symbol]) -> tuple[date | None, date | None]:
        ids = [symbol.id for symbol in symbols]
        if not ids:
            return None, None
        row = self.db.execute(
            select(func.min(Candle.date), func.max(Candle.date)).where(Candle.symbol_id.in_(ids), Candle.timeframe == "daily")
        ).one()
        return row[0], row[1]

    def _risk_values(self, base: float) -> list[float]:
        return sorted({round(max(0.5, min(2.0, value)), 2) for value in (base - 0.5, base, base + 0.5)})

    def _holding_values(self, base: int) -> list[int]:
        return sorted({max(5, min(60, value)) for value in (base - 5, base, base + 10)})

    def _example_windows(self) -> list[WalkForwardWindow]:
        return [
            WalkForwardWindow(date(2018, 1, 1), date(2021, 12, 31), date(2022, 1, 1), date(2022, 12, 31)),
            WalkForwardWindow(date(2019, 1, 1), date(2022, 12, 31), date(2023, 1, 1), date(2023, 12, 31)),
            WalkForwardWindow(date(2020, 1, 1), date(2023, 12, 31), date(2024, 1, 1), date(2024, 12, 31)),
        ]
