from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import FundamentalSnapshot, Symbol
from app.services.technical import TechnicalAnalyzer, clamp, finite


@dataclass(frozen=True)
class RiskSettings:
    min_risk_reward: float = 1.5
    preferred_risk_reward: float = 2.0
    min_average_volume: float = 100_000
    high_relative_volume_floor: float = 0.6
    overextended_pct: float = 10.0
    very_high_volatility_score: float = 78.0
    insufficient_data_points: int = 200
    max_drawdown_warning_pct: float = 25.0
    weak_backtest_trade_count: int = 20
    weak_backtest_profit_factor: float = 1.1


class RiskEngine:
    def __init__(self, db: Session, settings: RiskSettings | None = None) -> None:
        self.db = db
        self.settings = settings or RiskSettings()
        self.technical = TechnicalAnalyzer(db)

    def settings_payload(self) -> dict:
        return {
            **asdict(self.settings),
            "final_authority": True,
            "safety": "Risk engine can downgrade any strategy idea to NO CLEAR SETUP / AVOID. Research only.",
        }

    def review_symbol(self, symbol_ref: str, market: str | None = None) -> dict:
        symbol = self.technical.resolve_symbol(symbol_ref, market)
        technical = self.technical.analyze_symbol(symbol)
        idea = {
            "symbol": symbol.ticker,
            "market": symbol.market,
            "strategy_name": "Manual Risk Review",
            "stop_loss_zone": "data unavailable",
            "risk_reward": None,
            "invalidation_condition": "data unavailable",
            "risk_label": "research only",
            "final_category": "no clear setup",
            "bearish_risks": [],
        }
        return self.review_idea(idea, technical, symbol)

    def review_idea(self, idea: dict, technical: dict | None = None, symbol: Symbol | None = None) -> dict:
        if symbol is None:
            symbol = self.technical.resolve_symbol(idea["symbol"], idea.get("market"))
        if technical is None:
            technical = self.technical.analyze_symbol(symbol)

        rejection_reasons: list[str] = []
        warnings: list[str] = []
        rr = finite(idea.get("risk_reward"))
        stop_zone = str(idea.get("stop_loss_zone") or "").strip().lower()
        invalidation = str(idea.get("invalidation_condition") or "").strip().lower()

        if not stop_zone or "data unavailable" in stop_zone:
            rejection_reasons.append("No clear stop-loss zone.")
        if rr is None:
            rejection_reasons.append("Risk/reward is unavailable.")
        elif rr < self.settings.min_risk_reward:
            rejection_reasons.append("Risk/reward is below 1.5.")
        elif rr < self.settings.preferred_risk_reward:
            warnings.append("Risk/reward is acceptable but below the preferred 2.0.")
        if not invalidation or "data unavailable" in invalidation or "unclear" in invalidation:
            rejection_reasons.append("Invalidation condition is unclear.")

        indicators = technical.get("indicators", {})
        avg_volume = finite(indicators.get("volume_ma20"))
        relative_volume = finite(indicators.get("relative_volume"))
        liquidity_risk = self._liquidity_risk(avg_volume, relative_volume)
        if liquidity_risk >= 80:
            rejection_reasons.append("Stock appears extremely illiquid.")

        overextension = self._overextension_pct(technical)
        strategy_allows_extension = "Breakout" in idea.get("strategy_name", "")
        if overextension is not None and overextension > self.settings.overextended_pct and not strategy_allows_extension:
            rejection_reasons.append("Setup is highly overextended.")

        volatility_risk = clamp(float(technical.get("volatility_score", 100)))
        if volatility_risk >= self.settings.very_high_volatility_score and idea.get("risk_label") != "high risk":
            rejection_reasons.append("Very high volatility setup is not marked HIGH RISK.")

        data_quality_risk = self._data_quality_risk(technical)
        if data_quality_risk >= 90:
            rejection_reasons.append("Insufficient historical data.")

        trend_risk = self._trend_risk(technical)
        event_risk, event_warnings = self._event_risk(symbol)
        warnings.extend(event_warnings)

        backtest_warnings = self._strategy_history_warnings(idea.get("strategy_name", ""))
        warnings.extend(backtest_warnings)

        drawdown = indicators.get("distance_from_52_week_high_pct")
        if isinstance(drawdown, (int, float)) and drawdown < -self.settings.max_drawdown_warning_pct:
            warnings.append("Drawdown from 52-week high is elevated.")

        risk_score = clamp(
            volatility_risk * 0.28
            + liquidity_risk * 0.18
            + trend_risk * 0.18
            + event_risk * 0.08
            + data_quality_risk * 0.20
            + (0 if rr and rr >= self.settings.preferred_risk_reward else 12)
        )
        final_risk_label = "low" if risk_score < 35 else "medium" if risk_score < 60 else "high" if risk_score < 78 else "avoid"
        approved = not rejection_reasons and final_risk_label != "avoid"

        if not approved and final_risk_label != "avoid":
            final_risk_label = "avoid"

        return {
            "symbol": symbol.ticker,
            "market": symbol.market,
            "approved_for_watchlist": approved,
            "rejected_for_watchlist": not approved,
            "rejection_reasons": rejection_reasons,
            "warnings": warnings,
            "risk_score": round(risk_score, 1),
            "volatility_risk": round(volatility_risk, 1),
            "liquidity_risk": round(liquidity_risk, 1),
            "trend_risk": round(trend_risk, 1),
            "event_risk": round(event_risk, 1),
            "data_quality_risk": round(data_quality_risk, 1),
            "risk_reward": rr,
            "invalidation_condition": idea.get("invalidation_condition") or "data unavailable",
            "final_risk_label": final_risk_label,
            "explanation": self._explanation(approved, rejection_reasons, warnings, risk_score),
        }

    def enforce(self, idea: dict, technical: dict | None = None, symbol: Symbol | None = None) -> dict:
        review = self.review_idea(idea, technical=technical, symbol=symbol)
        idea["risk_review"] = review
        idea["risk_label"] = review["final_risk_label"]
        if not review["approved_for_watchlist"]:
            idea["final_category"] = "avoid"
            idea["setup_score"] = min(float(idea.get("setup_score") or 0), 35.0)
            idea["confidence_score"] = min(float(idea.get("confidence_score") or 0), 20.0)
            idea["bearish_risks"] = list(dict.fromkeys([*idea.get("bearish_risks", []), *review["rejection_reasons"]]))
        return idea

    def dashboard(self, market: str | None = None) -> dict:
        statement = select(Symbol)
        if market:
            statement = statement.where(Symbol.market == market.upper())
        reviews = [self.review_symbol(symbol.ticker, symbol.market) for symbol in self.db.scalars(statement.order_by(Symbol.market, Symbol.ticker))]
        return {
            "settings": self.settings_payload(),
            "summary": {
                "reviewed": len(reviews),
                "approved": sum(item["approved_for_watchlist"] for item in reviews),
                "rejected": sum(item["rejected_for_watchlist"] for item in reviews),
                "high_or_avoid": sum(item["final_risk_label"] in {"high", "avoid"} for item in reviews),
            },
            "reviews": reviews,
        }

    def _liquidity_risk(self, avg_volume: float | None, relative_volume: float | None) -> float:
        if avg_volume is None:
            return 75.0
        if avg_volume < self.settings.min_average_volume * 0.25:
            return 95.0
        if avg_volume < self.settings.min_average_volume:
            return 78.0
        if relative_volume is not None and relative_volume < self.settings.high_relative_volume_floor:
            return 62.0
        return 25.0

    def _overextension_pct(self, technical: dict) -> float | None:
        close = finite(technical.get("latest_close"))
        ema20 = finite(technical.get("indicators", {}).get("ema20"))
        if close is None or ema20 in (None, 0):
            return None
        return (close - ema20) / ema20 * 100

    def _trend_risk(self, technical: dict) -> float:
        trend = technical.get("trend")
        score = finite(technical.get("trend_strength_score")) or 0
        if trend == "bearish":
            return 85.0
        if trend == "sideways":
            return 55.0
        return clamp(100 - score)

    def _data_quality_risk(self, technical: dict) -> float:
        points = int(technical.get("data_points") or 0)
        if points < 30:
            return 100.0
        if points < self.settings.insufficient_data_points:
            return 72.0
        if technical.get("flags", {}).get("data_insufficient"):
            return 65.0
        return 20.0

    def _event_risk(self, symbol: Symbol) -> tuple[float, list[str]]:
        warnings: list[str] = []
        raw = {}
        snapshot = self.db.scalar(
            select(FundamentalSnapshot)
            .where(FundamentalSnapshot.symbol_id == symbol.id)
            .order_by(FundamentalSnapshot.as_of.desc())
        )
        if snapshot and snapshot.raw_json:
            try:
                raw = json.loads(snapshot.raw_json)
            except json.JSONDecodeError:
                raw = {}
        now = datetime.now(timezone.utc)
        for key, label in (("earningsTimestamp", "earnings date"), ("exDividendDate", "ex-dividend date")):
            value = raw.get(key)
            if isinstance(value, (int, float)):
                event_time = datetime.fromtimestamp(value, tz=timezone.utc)
                if abs(event_time - now) <= timedelta(days=10):
                    warnings.append(f"Near major event: {label}.")
                    return 65.0, warnings
        return 10.0, warnings

    def _strategy_history_warnings(self, strategy_name: str) -> list[str]:
        # Backtest persistence is optional for early usage; warn clearly until validation exists.
        if not strategy_name or strategy_name == "Manual Risk Review":
            return []
        return ["Strategy backtest/validation history is unavailable or not yet strong enough for confidence."]

    def _explanation(self, approved: bool, rejection_reasons: list[str], warnings: list[str], risk_score: float) -> str:
        if approved:
            base = f"Risk review approved this as a manual watchlist idea with risk score {risk_score:.1f}."
        else:
            base = "Risk engine rejected this as a serious watchlist opportunity."
        if rejection_reasons:
            return f"{base} Rejections: {'; '.join(rejection_reasons)}"
        if warnings:
            return f"{base} Warnings: {'; '.join(warnings[:3])}"
        return base
