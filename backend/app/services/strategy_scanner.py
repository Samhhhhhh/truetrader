from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.disclaimer import NOT_FINANCIAL_ADVICE
from app.db.models import Symbol, Watchlist, WatchlistItem
from app.services.fundamentals import FundamentalAnalyzer
from app.services.risk import RiskEngine
from app.services.technical import TechnicalAnalyzer


class StrategyScanner:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.technical = TechnicalAnalyzer(db)
        self.fundamental = FundamentalAnalyzer(db)
        self.risk = RiskEngine(db)

    def scan(self, market: str | None = None, strategy: str | None = None) -> list[dict]:
        ideas: list[dict] = []
        for symbol in self._symbols(market):
            technical = self.technical.analyze_symbol(symbol)
            fundamental = self.fundamental.analyze_symbol(symbol)
            candidates = [
                self._swing_breakout(symbol, technical),
                self._trend_pullback(symbol, technical),
                self._quality_momentum(symbol, technical, fundamental),
                self._oversold_bounce(symbol, technical),
            ]
            selected = [idea for idea in candidates if strategy is None or idea["strategy_name"] == strategy]
            usable = [idea for idea in selected if idea["final_category"] != "no clear setup"]
            reviewed = [self.risk.enforce(idea, technical=technical, symbol=symbol) for idea in (usable or [self._no_clear_setup(symbol, technical, strategy)])]
            ideas.extend(reviewed)
        return sorted(ideas, key=lambda item: item["setup_score"], reverse=True)

    def scan_filter(self, name: str) -> list[dict]:
        if name == "breakouts":
            return [i for i in self.scan(strategy="Swing Breakout Watchlist") if i["final_category"] != "no clear setup"]
        if name == "pullbacks":
            return [i for i in self.scan(strategy="Trend Pullback Watchlist") if i["final_category"] != "no clear setup"]
        if name == "trending":
            return [i for i in self.scan() if i["trend"] == "bullish" and i["setup_score"] >= 60]
        if name == "near-support":
            return [i for i in self.scan() if "near support" in " ".join(i["bullish_reasons"]).lower()]
        if name == "near-resistance":
            return [i for i in self.scan() if "resistance" in " ".join(i["bullish_reasons"]).lower()]
        if name == "high-relative-volume":
            return [i for i in self.scan() if "relative volume" in " ".join(i["bullish_reasons"]).lower()]
        if name == "52-week-high-watchlist":
            return [i for i in self.scan() if "52-week high" in " ".join(i["bullish_reasons"]).lower()]
        return self.scan()

    def _symbols(self, market: str | None) -> list[Symbol]:
        watchlist = self.db.scalar(select(Watchlist).where(Watchlist.name == "Core Watchlist"))
        statement = select(Symbol)
        if watchlist:
            statement = statement.join(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist.id)
        if market:
            statement = statement.where(Symbol.market == market.upper())
        return list(self.db.scalars(statement.order_by(Symbol.market, Symbol.ticker)))

    def _zones(self, technical: dict) -> tuple[str, str, str, str, float | None]:
        close = technical.get("latest_close")
        atr = technical.get("indicators", {}).get("atr14")
        support = technical.get("support_levels", [None])[0] if technical.get("support_levels") else None
        if not close or not atr:
            return ("data unavailable", "data unavailable", "data unavailable", "data unavailable", None)
        entry = f"{close - atr * 0.25:.2f} to {close + atr * 0.25:.2f}"
        stop_base = support if support and support < close else close - atr * 1.6
        stop = f"{stop_base - atr * 0.2:.2f} to {stop_base:.2f}"
        target_1 = f"{close + atr * 2.2:.2f}"
        target_2 = f"{close + atr * 3.4:.2f}"
        risk = close - stop_base
        reward = close + atr * 2.2 - close
        rr = round(reward / risk, 2) if risk > 0 else None
        return entry, stop, target_1, target_2, rr

    def _base(self, symbol: Symbol, strategy_name: str, technical: dict) -> dict:
        entry, stop, target_1, target_2, rr = self._zones(technical)
        return {
            "symbol": symbol.ticker,
            "market": symbol.market,
            "strategy_name": strategy_name,
            "timeframe": "daily swing / position research",
            "entry_zone": entry,
            "stop_loss_zone": stop,
            "target_1": target_1,
            "target_2": target_2,
            "risk_reward": rr,
            "setup_score": 0.0,
            "confidence_score": 0.0,
            "bullish_reasons": [],
            "bearish_risks": [],
            "invalidation_condition": "Manual idea is invalid if price closes below the stop-loss review zone.",
            "risk_label": "research only",
            "final_category": "no clear setup",
            "trend": technical.get("trend", "sideways"),
            "volume_label": "high relative volume" if technical.get("flags", {}).get("high_relative_volume") else "normal volume",
            "not_financial_advice_disclaimer": NOT_FINANCIAL_ADVICE,
        }

    def _swing_breakout(self, symbol: Symbol, technical: dict) -> dict:
        idea = self._base(symbol, "Swing Breakout Watchlist", technical)
        rel_volume = technical.get("indicators", {}).get("relative_volume") or 0
        close = technical.get("latest_close")
        sma50 = technical.get("indicators", {}).get("sma50")
        sma200 = technical.get("indicators", {}).get("sma200")
        above_mas = close and sma50 and sma200 and close > sma50 and close > sma200
        rr_ok = idea["risk_reward"] is not None and idea["risk_reward"] >= 1.5
        if "breakout" in technical["breakout_status"] and rel_volume >= 1.5 and above_mas and technical["trend_strength_score"] > 55 and rr_ok:
            idea["setup_score"] = min(100, technical["technical_score"] + 8)
            idea["confidence_score"] = min(100, idea["setup_score"] * 0.82)
            idea["bullish_reasons"] = ["price closed above recent resistance", "relative volume is above 1.5x", "price is above 50 SMA and 200 SMA"]
            idea["bearish_risks"] = technical["warning_badges"] or ["breakouts can fail without follow-through"]
            idea["risk_label"] = "manual review"
            idea["final_category"] = "swing watchlist"
        return self._reject_if_needed(idea, technical)

    def _trend_pullback(self, symbol: Symbol, technical: dict) -> dict:
        idea = self._base(symbol, "Trend Pullback Watchlist", technical)
        rsi = technical.get("indicators", {}).get("rsi14")
        rr_ok = idea["risk_reward"] is not None and idea["risk_reward"] >= 1.5
        if technical["trend"] == "bullish" and "pullback" in technical["pullback_status"] and (rsi is None or rsi < 70) and rr_ok:
            idea["setup_score"] = technical["technical_score"]
            idea["confidence_score"] = min(100, idea["setup_score"] * 0.78)
            idea["bullish_reasons"] = ["uptrend remains intact", "price is near 20 EMA, 50 SMA, or support", "RSI is not extremely overbought"]
            idea["bearish_risks"] = technical["warning_badges"] or ["pullback can become a trend break"]
            idea["risk_label"] = "manual review"
            idea["final_category"] = "swing watchlist"
        return self._reject_if_needed(idea, technical)

    def _quality_momentum(self, symbol: Symbol, technical: dict, fundamental: dict) -> dict:
        idea = self._base(symbol, "Long-Term Quality Momentum Watchlist", technical)
        investing_score = fundamental["scores"]["final_investing_score"]
        close = technical.get("latest_close")
        sma200 = technical.get("indicators", {}).get("sma200")
        if investing_score >= 65 and close and sma200 and close > sma200 and not fundamental["red_flags"]:
            idea["setup_score"] = round((investing_score + technical["technical_score"]) / 2, 1)
            idea["confidence_score"] = min(100, idea["setup_score"] * 0.8)
            idea["bullish_reasons"] = ["investing score is strong", "price is above 200 SMA", "no major red flags were detected"]
            idea["bearish_risks"] = fundamental["valuation_warnings"] or ["valuation and fundamentals still require manual review"]
            idea["risk_label"] = "research only"
            idea["final_category"] = "investing watchlist"
        return self._reject_if_needed(idea, technical)

    def _oversold_bounce(self, symbol: Symbol, technical: dict) -> dict:
        idea = self._base(symbol, "Oversold Bounce Watchlist", technical)
        rsi = technical.get("indicators", {}).get("rsi14")
        if technical.get("flags", {}).get("near_support") and rsi is not None and 28 <= rsi <= 42 and technical["trend"] != "bearish":
            idea["setup_score"] = max(35, technical["technical_score"] - 10)
            idea["confidence_score"] = min(55, idea["setup_score"] * 0.65)
            idea["bullish_reasons"] = ["price is near support", "RSI is low enough for a bounce watch", "requires confirmation"]
            idea["bearish_risks"] = ["high-risk label mandatory", "bounce setups can fail quickly", *technical["warning_badges"]]
            idea["risk_label"] = "high risk"
            idea["final_category"] = "high risk"
        return self._reject_if_needed(idea, technical)

    def _reject_if_needed(self, idea: dict, technical: dict) -> dict:
        risks = []
        if idea["risk_reward"] is None or idea["risk_reward"] < 1.5:
            risks.append("risk/reward below 1.5 or unavailable")
        if technical.get("indicators", {}).get("relative_volume") is not None and technical["indicators"]["relative_volume"] < 0.6:
            risks.append("volume too weak")
        if technical["trend_strength_score"] < 35:
            risks.append("trend too weak")
        if technical["volatility_score"] > 78:
            risks.append("volatility too high")
        if technical.get("flags", {}).get("data_insufficient"):
            risks.append("data insufficient")
        if idea["final_category"] != "no clear setup" and risks:
            idea["bearish_risks"].extend(risks)
            idea["risk_label"] = "high risk" if "volatility too high" in risks else idea["risk_label"]
        return idea

    def _no_clear_setup(self, symbol: Symbol, technical: dict, strategy: str | None) -> dict:
        idea = self._base(symbol, strategy or "No Clear Setup Detector", technical)
        idea["setup_score"] = max(0, min(45, technical.get("technical_score", 0)))
        idea["confidence_score"] = 20.0
        idea["bullish_reasons"] = ["No complete strategy rule set is currently satisfied."]
        idea["bearish_risks"] = ["setup unclear", "requires manual review", *technical.get("warning_badges", [])]
        idea["risk_label"] = "avoid" if technical.get("risk_level") == "high" else "research only"
        idea["final_category"] = "avoid" if technical.get("risk_level") == "high" else "no clear setup"
        return idea
