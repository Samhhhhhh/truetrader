from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.disclaimer import NOT_FINANCIAL_ADVICE
from app.db.models import Symbol, ValidationRun, Watchlist, WatchlistItem
from app.services.fundamentals import FundamentalAnalyzer
from app.services.risk import RiskEngine
from app.services.strategy_scanner import StrategyScanner
from app.services.technical import TechnicalAnalyzer, clamp


class OpportunityRankingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.technical = TechnicalAnalyzer(db)
        self.fundamental = FundamentalAnalyzer(db)
        self.risk = RiskEngine(db)
        self.scanner = StrategyScanner(db)

    def rankings(self, market: str | None = None) -> dict:
        ideas = self.scanner.scan(market=market)
        best_by_symbol = self._best_ideas(ideas)
        rows = []
        rejected = []
        validation = self._validation_strength()
        for symbol in self._symbols(market):
            technical = self.technical.analyze_symbol(symbol)
            fundamental = self.fundamental.analyze_symbol(symbol)
            idea = best_by_symbol.get((symbol.market, symbol.ticker))
            review = idea.get("risk_review") if idea else self.risk.review_symbol(symbol.ticker, symbol.market)
            risk_score = float(review.get("risk_score", technical["risk_score"]) if review else technical["risk_score"])
            strategy_score = self._strategy_score(idea, validation)
            technical_score = float(technical["technical_score"])
            fundamental_score = float(fundamental["scores"]["final_investing_score"])
            risk_component = max(0.0, 100.0 - risk_score)
            final_score = clamp(
                technical_score * 0.3
                + fundamental_score * 0.22
                + risk_component * 0.22
                + strategy_score * 0.18
                + validation["score"] * 0.08
            )
            approved = bool(review and review.get("approved_for_watchlist"))
            category = self._category(final_score, risk_score, approved, idea)
            row = {
                "symbol": symbol.ticker,
                "name": symbol.name,
                "market": symbol.market,
                "asset_type": symbol.asset_type,
                "latest_price": technical.get("latest_close"),
                "trend": technical["trend"],
                "technical_score": round(technical_score, 1),
                "fundamental_score": round(fundamental_score, 1),
                "risk_score": round(risk_score, 1),
                "strategy_score": round(strategy_score, 1),
                "validation_score": validation["score"],
                "final_opportunity_score": round(final_score, 1),
                "ranking_category": category,
                "approved_for_watchlist": approved,
                "strategy_name": idea.get("strategy_name") if idea else "No Clear Setup Detector",
                "risk_label": review.get("final_risk_label") if review else "avoid",
                "score_breakdown": {
                    "technical": self._score_reason("technical", technical_score),
                    "fundamental": self._score_reason("fundamental", fundamental_score),
                    "risk": self._score_reason("risk", risk_component),
                    "strategy": self._score_reason("strategy", strategy_score),
                    "validation": validation["message"],
                },
                "high_reasons": self._high_reasons(technical, fundamental, idea, validation),
                "low_reasons": self._low_reasons(technical, fundamental, review, idea),
                "explanation": self._explanation(symbol.ticker, final_score, category, approved),
                "not_financial_advice_disclaimer": NOT_FINANCIAL_ADVICE,
            }
            if category == "avoid" or not approved:
                rejected.append({**row, "rejection_reasons": (review or {}).get("rejection_reasons", ["No clear approved setup."])})
            rows.append(row)
        ranked = sorted(rows, key=lambda item: item["final_opportunity_score"], reverse=True)
        return {
            "rankings": ranked,
            "top_10_ideas": [row for row in ranked if row["approved_for_watchlist"]][:10],
            "rejected_ideas": sorted(rejected, key=lambda item: item["risk_score"], reverse=True),
            "validation_context": validation,
        }

    def _symbols(self, market: str | None) -> list[Symbol]:
        watchlist = self.db.scalar(select(Watchlist).where(Watchlist.name == "Core Watchlist"))
        statement = select(Symbol)
        if watchlist:
            statement = statement.join(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist.id)
        if market:
            statement = statement.where(Symbol.market == market.upper())
        return list(self.db.scalars(statement.order_by(Symbol.market, Symbol.ticker)))

    def _best_ideas(self, ideas: list[dict]) -> dict[tuple[str, str], dict]:
        best = {}
        for idea in ideas:
            key = (idea["market"], idea["symbol"])
            current = best.get(key)
            if current is None or idea["setup_score"] > current["setup_score"]:
                best[key] = idea
        return best

    def _validation_strength(self) -> dict:
        run = self.db.scalar(select(ValidationRun).order_by(ValidationRun.created_at.desc()))
        if not run:
            return {"score": 35.0, "message": "No saved walk-forward validation yet; strategy confidence is conservative."}
        return {"score": round(run.robustness_score, 1), "message": f"Latest validation status: {run.status}."}

    def _strategy_score(self, idea: dict | None, validation: dict) -> float:
        if not idea:
            return 20.0
        score = float(idea.get("setup_score", 0)) * 0.55 + float(idea.get("confidence_score", 0)) * 0.25 + validation["score"] * 0.2
        if idea.get("risk_review", {}).get("rejected_for_watchlist"):
            score -= 25
        if idea.get("risk_reward") and idea["risk_reward"] >= 2:
            score += 8
        return clamp(score)

    def _category(self, score: float, risk_score: float, approved: bool, idea: dict | None) -> str:
        if not approved or risk_score >= 80 or not idea:
            return "avoid"
        if score >= 82 and risk_score < 35:
            return "elite watchlist"
        if score >= 68 and risk_score < 55:
            return "strong watchlist"
        if score >= 58:
            return "good but risky"
        if score >= 45:
            return "wait for confirmation"
        if score >= 32:
            return "weak setup"
        return "avoid"

    def _score_reason(self, label: str, score: float) -> str:
        if score >= 70:
            return f"{label.title()} score is supportive."
        if score >= 50:
            return f"{label.title()} score is mixed and needs manual review."
        return f"{label.title()} score is weak or data is limited."

    def _high_reasons(self, technical: dict, fundamental: dict, idea: dict | None, validation: dict) -> list[str]:
        reasons = []
        if technical["technical_score"] >= 65:
            reasons.append("technical structure is constructive")
        if fundamental["scores"]["final_investing_score"] >= 60:
            reasons.append("fundamental score is supportive")
        if idea and idea.get("risk_reward") and idea["risk_reward"] >= 2:
            reasons.append("risk/reward is at least 2 for manual review")
        if validation["score"] >= 65:
            reasons.append("latest validation context is supportive")
        return reasons or ["No dominant positive reason; keep research conservative."]

    def _low_reasons(self, technical: dict, fundamental: dict, review: dict | None, idea: dict | None) -> list[str]:
        reasons = []
        reasons.extend(technical.get("warning_badges", [])[:3])
        reasons.extend(fundamental.get("red_flags", [])[:3])
        if review:
            reasons.extend(review.get("rejection_reasons", [])[:3])
        if not idea:
            reasons.append("no strategy match found")
        return sorted(set(reasons))[:6] or ["No major low-score reason found."]

    def _explanation(self, symbol: str, score: float, category: str, approved: bool) -> str:
        gate = "passed the risk gate" if approved else "did not pass the risk gate"
        return f"{symbol} ranks as {category} with a final opportunity score of {score:.1f}; it {gate}. This is research-only ranking."
