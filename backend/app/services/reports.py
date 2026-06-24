from __future__ import annotations

import csv
from collections import Counter
from datetime import date, datetime, timezone
from io import StringIO
import json
from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import BacktestRun, ResearchJournalEntry, ValidationRun
from app.services.dashboard import DashboardService
from app.services.ideas import IdeaService
from app.services.opportunities import OpportunityRankingService
from app.services.risk import RiskEngine
from app.services.strategy_scanner import StrategyScanner


def _loads(value: str | None, fallback: Any) -> Any:
    try:
        return json.loads(value or "")
    except json.JSONDecodeError:
        return fallback


def _avg(values: list[float | int | None]) -> float:
    clean = [float(value) for value in values if isinstance(value, (int, float))]
    return round(mean(clean), 2) if clean else 0.0


class ReportService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def build(
        self,
        start_date: date | None = None,
        end_date: date | None = None,
        market: str | None = None,
        strategy: str | None = None,
        symbol: str | None = None,
        idea_type: str | None = None,
    ) -> dict:
        filters = {
            "start_date": start_date,
            "end_date": end_date,
            "market": market.upper() if market else None,
            "strategy": strategy,
            "symbol": symbol.upper() if symbol else None,
            "idea_type": idea_type,
        }
        dashboard = self._safe("market overview", lambda: DashboardService(self.db).overview(), {})
        ideas = self._filtered_ideas(IdeaService(self.db).generate_ideas(), filters)
        scanner = self._filtered_strategy_ideas(StrategyScanner(self.db).scan(market=filters["market"], strategy=strategy), filters)
        opportunities = self._safe("opportunity ranking", lambda: OpportunityRankingService(self.db).rankings(market=filters["market"]), {})
        risk = self._safe("risk dashboard", lambda: RiskEngine(self.db).dashboard(market=filters["market"]), {"summary": {}, "reviews": []})
        backtests = self._backtests(filters)
        validations = self._validations(filters)
        journal = self._journal(filters)

        metrics = self._metrics(ideas, scanner, opportunities, risk, backtests, validations, journal)
        reports = {
            "market_overview_report": dashboard,
            "watchlist_report": dashboard.get("watchlist_rows", []),
            "technical_scanner_report": self._technical_report(dashboard.get("watchlist_rows", [])),
            "fundamental_screener_report": self._fundamental_report(dashboard.get("watchlist_rows", [])),
            "strategy_scanner_report": scanner,
            "backtest_report": backtests,
            "walk_forward_validation_report": validations,
            "risk_report": risk,
            "research_journal_report": journal,
            "weekly_review": self._journal_review("weekly"),
            "monthly_review": self._journal_review("monthly"),
        }
        return {
            "generated_at": datetime.now(timezone.utc),
            "filters": filters,
            "summary": {
                "research_only": True,
                "no_live_trading": True,
                "no_paper_trading": True,
                "no_broker_execution": True,
                "active_filters": {key: str(value) for key, value in filters.items() if value},
            },
            "reports": reports,
            "metrics": metrics,
            "reality_check": self._reality_check(metrics, backtests, validations),
            "warnings": [
                "Research-only analytics. No live trading, no paper trading, and no order placement.",
                "Historical returns and scores do not guarantee future performance.",
                "Missing or stale data can change every report and explanation.",
            ],
        }

    def export_csv(self, **filters: Any) -> str:
        report = self.build(**filters)
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(["section", "metric", "value"])
        for key, value in report["metrics"].items():
            writer.writerow(["metrics", key, value])
        for item in report["reality_check"]:
            writer.writerow(["reality_check", item["question"], item["answer"]])
        writer.writerow([])
        writer.writerow(["symbol", "market", "technical_score", "fundamental_score", "risk_score", "setup_status"])
        for row in report["reports"].get("watchlist_report", []):
            writer.writerow([
                row.get("symbol"),
                row.get("market"),
                row.get("technical_score"),
                row.get("fundamental_score"),
                row.get("risk_score"),
                row.get("setup_status"),
            ])
        return output.getvalue()

    def _safe(self, label: str, func, fallback: Any) -> Any:
        try:
            return func()
        except Exception as exc:
            return {"error": f"{label} unavailable: {exc}", "items": fallback}

    def _filtered_ideas(self, ideas: list[dict], filters: dict) -> list[dict]:
        rows = []
        for idea in ideas:
            if filters["market"] and idea.get("market") != filters["market"]:
                continue
            if filters["symbol"] and idea.get("symbol") != filters["symbol"]:
                continue
            if filters["idea_type"] and idea.get("idea_type") != filters["idea_type"]:
                continue
            rows.append(idea)
        return rows

    def _filtered_strategy_ideas(self, ideas: list[dict], filters: dict) -> list[dict]:
        rows = []
        for idea in ideas:
            if filters["symbol"] and idea.get("symbol") != filters["symbol"]:
                continue
            if filters["idea_type"] and idea.get("final_category") != filters["idea_type"]:
                continue
            rows.append(idea)
        return rows

    def _backtests(self, filters: dict) -> list[dict]:
        statement = select(BacktestRun).order_by(BacktestRun.created_at.desc())
        if filters["market"]:
            statement = statement.where(BacktestRun.market == filters["market"])
        if filters["strategy"]:
            statement = statement.where(BacktestRun.strategy_name == filters["strategy"])
        if filters["start_date"]:
            statement = statement.where(BacktestRun.created_at >= datetime.combine(filters["start_date"], datetime.min.time()))
        if filters["end_date"]:
            statement = statement.where(BacktestRun.created_at <= datetime.combine(filters["end_date"], datetime.max.time()))
        runs = list(self.db.scalars(statement.limit(100)))
        return [
            {
                "id": run.id,
                "strategy_name": run.strategy_name,
                "market": run.market,
                "created_at": run.created_at,
                "results": _loads(run.results_json, {}),
                "warnings": _loads(run.warnings_json, []),
                "status": run.status,
            }
            for run in runs
        ]

    def _validations(self, filters: dict) -> list[dict]:
        statement = select(ValidationRun).order_by(ValidationRun.created_at.desc())
        if filters["market"]:
            statement = statement.where(ValidationRun.market == filters["market"])
        if filters["strategy"]:
            statement = statement.where(ValidationRun.strategy_name == filters["strategy"])
        if filters["start_date"]:
            statement = statement.where(ValidationRun.created_at >= datetime.combine(filters["start_date"], datetime.min.time()))
        if filters["end_date"]:
            statement = statement.where(ValidationRun.created_at <= datetime.combine(filters["end_date"], datetime.max.time()))
        runs = list(self.db.scalars(statement.limit(100)))
        return [
            {
                "id": run.id,
                "strategy_name": run.strategy_name,
                "market": run.market,
                "created_at": run.created_at,
                "robustness_score": run.robustness_score,
                "strategy_status": run.status,
                "results": _loads(run.results_json, {}),
                "warnings": _loads(run.warnings_json, []),
            }
            for run in runs
        ]

    def _journal(self, filters: dict) -> list[dict]:
        statement = select(ResearchJournalEntry).order_by(ResearchJournalEntry.entry_date.desc())
        if filters["market"]:
            statement = statement.where(ResearchJournalEntry.market == filters["market"])
        if filters["symbol"]:
            statement = statement.where(ResearchJournalEntry.symbol == filters["symbol"])
        if filters["strategy"]:
            statement = statement.where(ResearchJournalEntry.strategy == filters["strategy"])
        if filters["idea_type"]:
            statement = statement.where(ResearchJournalEntry.idea_type == filters["idea_type"])
        if filters["start_date"]:
            statement = statement.where(ResearchJournalEntry.entry_date >= filters["start_date"])
        if filters["end_date"]:
            statement = statement.where(ResearchJournalEntry.entry_date <= filters["end_date"])
        entries = list(self.db.scalars(statement.limit(500)))
        return [
            {
                "id": entry.id,
                "date": entry.entry_date,
                "symbol": entry.symbol,
                "market": entry.market,
                "idea_type": entry.idea_type,
                "strategy": entry.strategy,
                "setup_score": entry.setup_score,
                "risk_score": entry.risk_score,
                "mistake_category": entry.mistake_category,
                "reason_for_rejecting": entry.reason_for_rejecting,
                "tags": _loads(entry.tags_json, []),
            }
            for entry in entries
        ]

    def _journal_review(self, period: str) -> dict:
        from app.services.journal import ResearchJournalService

        return self._safe(f"{period} journal review", lambda: ResearchJournalService(self.db).review(period), {})

    def _technical_report(self, rows: list[dict]) -> dict:
        return {
            "score_distribution": self._distribution([row.get("technical_score") for row in rows]),
            "top_technical": sorted(rows, key=lambda row: row.get("technical_score") or 0, reverse=True)[:10],
            "weak_technical": sorted(rows, key=lambda row: row.get("technical_score") or 0)[:10],
        }

    def _fundamental_report(self, rows: list[dict]) -> dict:
        return {
            "score_distribution": self._distribution([row.get("fundamental_score") for row in rows]),
            "top_fundamental": sorted(rows, key=lambda row: row.get("fundamental_score") or 0, reverse=True)[:10],
            "weak_fundamental": sorted(rows, key=lambda row: row.get("fundamental_score") or 0)[:10],
        }

    def _distribution(self, values: list[Any]) -> dict[str, int]:
        buckets = {"0-25": 0, "25-50": 0, "50-75": 0, "75-100": 0}
        for value in values:
            if not isinstance(value, (int, float)):
                continue
            if value < 25:
                buckets["0-25"] += 1
            elif value < 50:
                buckets["25-50"] += 1
            elif value < 75:
                buckets["50-75"] += 1
            else:
                buckets["75-100"] += 1
        return buckets

    def _metrics(
        self,
        ideas: list[dict],
        scanner: list[dict],
        opportunities: dict,
        risk: dict,
        backtests: list[dict],
        validations: list[dict],
        journal: list[dict],
    ) -> dict:
        rejected = opportunities.get("rejected_ideas", []) if isinstance(opportunities, dict) else []
        backtest_results = [row["results"] for row in backtests]
        best_backtest = max(backtests, key=lambda row: row["results"].get("total_return", -10**9), default=None)
        worst_backtest = min(backtests, key=lambda row: row["results"].get("total_return", 10**9), default=None)
        market_counter = Counter(row.get("market") for row in ideas + scanner if row.get("market"))
        rejection_reasons = Counter()
        for item in rejected:
            rejection_reasons.update(item.get("rejection_reasons") or item.get("low_reasons") or ["manual review rejected"])
        for review in risk.get("reviews", []):
            rejection_reasons.update(review.get("rejection_reasons", []))
        mistake_counter = Counter(row.get("mistake_category") for row in journal if row.get("mistake_category"))
        warnings = Counter()
        for row in ideas:
            if row.get("data_quality_warning"):
                warnings.update([row["data_quality_warning"]])
        return {
            "number_of_ideas_generated": len(ideas) + len(scanner),
            "number_of_ideas_rejected": len(rejected) + int(risk.get("summary", {}).get("rejected", 0) or 0),
            "average_setup_score": _avg([row.get("setup_score") for row in ideas + scanner]),
            "average_risk_score": _avg([row.get("risk_score") for row in ideas] + [row.get("risk_review", {}).get("risk_score") for row in scanner if isinstance(row.get("risk_review"), dict)]),
            "best_backtested_strategy": best_backtest["strategy_name"] if best_backtest else None,
            "worst_backtested_strategy": worst_backtest["strategy_name"] if worst_backtest else None,
            "best_market": market_counter.most_common(1)[0][0] if market_counter else None,
            "worst_market": None,
            "robustness_score": _avg([row.get("robustness_score") for row in validations]),
            "backtest_return_after_costs": _avg([row.get("return_after_costs") for row in backtest_results]),
            "max_drawdown": _avg([row.get("max_drawdown") for row in backtest_results]),
            "profit_factor": _avg([row.get("profit_factor") for row in backtest_results]),
            "expectancy": _avg([row.get("expectancy") for row in backtest_results]),
            "common_rejection_reasons": dict(rejection_reasons.most_common(8)),
            "most_common_research_mistakes": dict(mistake_counter.most_common(8)),
            "data_quality_warnings": dict(warnings.most_common(8)),
        }

    def _reality_check(self, metrics: dict, backtests: list[dict], validations: list[dict]) -> list[dict]:
        latest_backtest = backtests[0]["results"] if backtests else {}
        latest_validation = validations[0] if validations else {}
        return [
            {
                "question": "Did the strategy beat benchmark?",
                "answer": self._yes_no(latest_backtest.get("comparison_against_buy_and_hold"), threshold=0),
                "detail": "Positive comparison versus buy-and-hold is required before confidence improves.",
            },
            {
                "question": "Was return worth the drawdown?",
                "answer": "needs review" if not latest_backtest else ("yes" if latest_backtest.get("total_return", 0) > latest_backtest.get("max_drawdown", 0) else "no"),
                "detail": "A high return is weak evidence if drawdown is similar or larger.",
            },
            {
                "question": "Did fees destroy the edge?",
                "answer": "yes" if latest_backtest and latest_backtest.get("return_after_costs", 0) < latest_backtest.get("return_before_costs", 0) * 0.5 else "needs review",
                "detail": "Compare return before costs with return after costs.",
            },
            {
                "question": "Is sample size enough?",
                "answer": "yes" if latest_backtest.get("number_of_trades", 0) >= 30 else "no",
                "detail": "Small samples are not enough for serious strategy confidence.",
            },
            {
                "question": "Is result robust across time?",
                "answer": "yes" if latest_validation.get("robustness_score", 0) >= 65 else "no",
                "detail": "Walk-forward robustness matters more than a single backtest.",
            },
            {
                "question": "Is this only a watchlist idea or a historically strong setup?",
                "answer": "historically strong but not guaranteed" if metrics.get("robustness_score", 0) >= 75 else "watchlist idea only",
                "detail": "Even strong historical results remain research-only.",
            },
        ]

    def _yes_no(self, value: Any, threshold: float) -> str:
        if not isinstance(value, (int, float)):
            return "needs review"
        return "yes" if value > threshold else "no"
