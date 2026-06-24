import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import FundamentalSnapshot, Symbol
from app.services.technical import TechnicalAnalyzer, clamp, finite


def pct_value(raw) -> float | None:
    value = finite(raw)
    if value is None:
        return None
    return value * 100 if abs(value) <= 3 else value


def metric(value, suffix: str = "") -> dict:
    if value is None:
        return {"value": None, "display": "data unavailable", "status": "data unavailable"}
    display = f"{value:.2f}{suffix}" if suffix else f"{value:.2f}"
    return {"value": round(value, 2), "display": display, "status": "available"}


class FundamentalAnalyzer:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.technical = TechnicalAnalyzer(db)

    def analyze(self, symbol_ref: str, market: str | None = None) -> dict:
        symbol = self.technical.resolve_symbol(symbol_ref, market)
        return self.analyze_symbol(symbol)

    def analyze_symbol(self, symbol: Symbol) -> dict:
        snapshot = self.db.scalar(
            select(FundamentalSnapshot)
            .where(FundamentalSnapshot.symbol_id == symbol.id)
            .order_by(FundamentalSnapshot.as_of.desc())
        )
        raw = self._raw(snapshot)
        technical = self.technical.analyze_symbol(symbol)

        revenue_growth = pct_value(raw.get("revenueGrowth"))
        profit_growth = pct_value(raw.get("earningsGrowth") or raw.get("earningsQuarterlyGrowth"))
        eps_growth = pct_value(raw.get("earningsGrowth"))
        roe = pct_value(raw.get("returnOnEquity"))
        roce = pct_value(raw.get("returnOnCapitalEmployed"))
        net_margin = pct_value(raw.get("profitMargins"))
        operating_margin = pct_value(raw.get("operatingMargins"))
        debt_equity = finite(raw.get("debtToEquity"))
        total_cash = finite(raw.get("totalCash"))
        total_debt = finite(raw.get("totalDebt"))
        cash_debt = (total_cash / total_debt) if total_cash is not None and total_debt not in (None, 0) else None
        interest_coverage = finite(raw.get("interestCoverage"))
        pe = finite(raw.get("trailingPE") or (snapshot.trailing_pe if snapshot else None))
        forward_pe = finite(raw.get("forwardPE") or (snapshot.forward_pe if snapshot else None))
        price_book = finite(raw.get("priceToBook") or (snapshot.price_to_book if snapshot else None))
        price_sales = finite(raw.get("priceToSalesTrailing12Months"))

        growth_score = self._growth_score([revenue_growth, profit_growth, eps_growth])
        quality_score = self._quality_score([roe, roce, net_margin, operating_margin], debt_equity)
        valuation_score = self._valuation_score(pe, forward_pe, price_book, price_sales)
        momentum_score = technical["technical_score"]
        missing_score_count = sum(value is None for value in (growth_score, quality_score, valuation_score))
        risk_score = self._risk_score(debt_equity, pe, technical, missing_score_count)
        available = [score for score in (growth_score, quality_score, valuation_score, momentum_score) if score is not None]
        final_score = round(sum(available) / len(available), 1) if available else 0.0
        classification = self._classification(final_score, valuation_score, risk_score, len(available))
        red_flags = self._red_flags(debt_equity, pe, net_margin, technical, risk_score, raw)

        return {
            "symbol": symbol.ticker,
            "name": symbol.name,
            "market": symbol.market,
            "growth": {
                "revenue_growth": metric(revenue_growth, "%"),
                "profit_growth": metric(profit_growth, "%"),
                "eps_growth": metric(eps_growth, "%"),
                "score": round(growth_score, 1) if growth_score is not None else 0.0,
                "explanation": self._explain_score("Growth", growth_score),
            },
            "profitability": {
                "roe": metric(roe, "%"),
                "roce": metric(roce, "%"),
                "net_margin": metric(net_margin, "%"),
                "operating_margin": metric(operating_margin, "%"),
                "score": round(quality_score, 1) if quality_score is not None else 0.0,
                "explanation": self._explain_score("Quality", quality_score),
            },
            "balance_sheet": {
                "debt_equity": metric(debt_equity),
                "cash_debt": metric(cash_debt),
                "interest_coverage": metric(interest_coverage),
            },
            "valuation": {
                "pe": metric(pe),
                "forward_pe": metric(forward_pe),
                "price_book": metric(price_book),
                "price_sales": metric(price_sales),
                "valuation_vs_own_history": metric(None),
                "valuation_vs_sector": metric(None),
                "score": round(valuation_score, 1) if valuation_score is not None else 0.0,
                "explanation": self._explain_score("Valuation", valuation_score),
            },
            "quality": {
                "profit_consistency": metric(None),
                "margin_stability": metric(None),
                "business_stability": metric(None),
                "free_cash_flow": metric(finite(raw.get("freeCashflow"))),
            },
            "market_strength": {
                "price_above_200_dma": self._price_above_200_dma(technical),
                "drawdown_from_high_pct": technical["indicators"].get("distance_from_52_week_high_pct"),
                "relative_strength": metric(None),
                "momentum_score": round(momentum_score, 1),
                "explanation": technical["explanation"],
            },
            "scores": {
                "growth_score": round(growth_score, 1) if growth_score is not None else 0.0,
                "quality_score": round(quality_score, 1) if quality_score is not None else 0.0,
                "valuation_score": round(valuation_score, 1) if valuation_score is not None else 0.0,
                "momentum_score": round(momentum_score, 1),
                "risk_score": round(risk_score, 1),
                "final_investing_score": final_score,
            },
            "classification": classification,
            "red_flags": red_flags,
            "valuation_warnings": [flag for flag in red_flags if "valuation" in flag.lower() or "expensive" in flag.lower()],
            "missing_data": self._missing_data(raw, snapshot),
            "explanation": self._final_explanation(symbol.ticker, final_score, classification, risk_score),
        }

    def _raw(self, snapshot: FundamentalSnapshot | None) -> dict:
        if not snapshot or not snapshot.raw_json:
            return {}
        try:
            return json.loads(snapshot.raw_json)
        except json.JSONDecodeError:
            return {}

    def _growth_score(self, values: list[float | None]) -> float | None:
        available = [value for value in values if value is not None]
        if not available:
            return None
        avg = sum(available) / len(available)
        return clamp(45 + avg * 1.2)

    def _quality_score(self, profitability_values: list[float | None], debt_equity: float | None) -> float | None:
        available = [value for value in profitability_values if value is not None]
        if not available and debt_equity is None:
            return None
        score = 45.0
        if available:
            score += min(35.0, sum(available) / len(available) * 0.9)
        if debt_equity is not None:
            score += 12 if debt_equity < 80 else -18 if debt_equity > 200 else 0
        return clamp(score)

    def _valuation_score(self, pe, forward_pe, price_book, price_sales) -> float | None:
        values = [value for value in (pe, forward_pe, price_book, price_sales) if value is not None]
        if not values:
            return None
        score = 70.0
        if pe is not None:
            score += 10 if pe < 25 else -15 if pe > 60 else 0
        if forward_pe is not None:
            score += 8 if forward_pe < 25 else -10 if forward_pe > 50 else 0
        if price_book is not None:
            score += 6 if price_book < 5 else -8 if price_book > 12 else 0
        if price_sales is not None:
            score += 6 if price_sales < 6 else -8 if price_sales > 15 else 0
        return clamp(score)

    def _risk_score(self, debt_equity, pe, technical: dict, missing_count: int) -> float:
        score = 25.0 + missing_count * 12.0
        if debt_equity is not None and debt_equity > 200:
            score += 25
        if pe is not None and pe > 70:
            score += 18
        if technical["trend"] == "bearish":
            score += 18
        score += min(25.0, technical["volatility_score"] * 0.25)
        return clamp(score)

    def _classification(self, final_score, valuation_score, risk_score, available_scores) -> str:
        if available_scores < 2:
            return "data insufficient"
        if risk_score >= 75:
            return "avoid for now"
        if risk_score >= 62:
            return "high risk"
        if final_score >= 72 and risk_score < 50:
            return "strong long-term watchlist"
        if final_score >= 60 and valuation_score is not None and valuation_score < 48:
            return "good but expensive"
        if final_score >= 50:
            return "watchlist only"
        return "avoid for now"

    def _red_flags(self, debt_equity, pe, net_margin, technical: dict, risk_score: float, raw: dict) -> list[str]:
        flags: list[str] = []
        if debt_equity is not None and debt_equity > 200:
            flags.append("high debt")
        if pe is not None and pe > 70:
            flags.append("expensive valuation")
        if net_margin is not None and net_margin < 5:
            flags.append("falling or weak margins")
        if technical["trend"] == "bearish":
            flags.append("weak trend")
        if technical["volatility_score"] > 65:
            flags.append("high volatility")
        if risk_score > 70:
            flags.append("high risk")
        if not raw:
            flags.append("missing data")
        return flags

    def _missing_data(self, raw: dict, snapshot: FundamentalSnapshot | None) -> list[str]:
        missing = []
        for label, key in (
            ("revenue growth", "revenueGrowth"),
            ("ROCE", "returnOnCapitalEmployed"),
            ("interest coverage", "interestCoverage"),
            ("valuation vs own history", "valuationHistory"),
            ("valuation vs sector", "sectorValuation"),
            ("relative strength", "relativeStrength"),
        ):
            if not raw or key not in raw or raw.get(key) is None:
                missing.append(label)
        if snapshot is None:
            missing.append("fundamental snapshot")
        return missing

    def _price_above_200_dma(self, technical: dict) -> str:
        close = technical.get("latest_close")
        sma200 = technical.get("indicators", {}).get("sma200")
        if close is None or sma200 is None:
            return "data unavailable"
        return "above 200 DMA" if close > sma200 else "below 200 DMA"

    def _explain_score(self, label: str, score: float | None) -> str:
        if score is None:
            return f"{label} score is data unavailable because the provider did not return enough fields."
        if score >= 70:
            return f"{label} score is strong based on available provider fields."
        if score >= 50:
            return f"{label} score is acceptable but needs manual review."
        return f"{label} score is weak based on available provider fields."

    def _final_explanation(self, symbol: str, score: float, classification: str, risk_score: float) -> str:
        return (
            f"{symbol} has a final investing score of {score:.1f} and is classified as {classification}. "
            f"The risk score is {risk_score:.1f}. Missing data is shown explicitly and not estimated."
        )
