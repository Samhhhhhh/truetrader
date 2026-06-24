from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import LatestPrice, Watchlist, WatchlistItem
from app.services.fundamentals import FundamentalAnalyzer
from app.services.technical import TechnicalAnalyzer


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.technical = TechnicalAnalyzer(db)
        self.fundamental = FundamentalAnalyzer(db)

    def overview(self) -> dict:
        watchlist = self.db.scalar(
            select(Watchlist)
            .options(selectinload(Watchlist.items).selectinload(WatchlistItem.symbol))
            .where(Watchlist.name == "Core Watchlist")
        )
        rows = []
        for item in watchlist.items if watchlist else []:
            symbol = item.symbol
            technical = self.technical.analyze_symbol(symbol)
            fundamental = self.fundamental.analyze_symbol(symbol)
            latest = self.db.scalar(select(LatestPrice).where(LatestPrice.symbol_id == symbol.id))
            rows.append(
                {
                    "symbol_id": symbol.id,
                    "symbol": symbol.ticker,
                    "name": symbol.name,
                    "market": symbol.market,
                    "asset_type": symbol.asset_type,
                    "latest_price": latest.price if latest else technical.get("latest_close"),
                    "daily_change": latest.change_percent if latest else None,
                    "trend": technical["trend"],
                    "technical_score": technical["technical_score"],
                    "fundamental_score": fundamental["scores"]["final_investing_score"],
                    "risk_score": max(technical["risk_score"], fundamental["scores"]["risk_score"]),
                    "setup_status": self._setup_status(technical, fundamental),
                    "data_updated_time": technical.get("data_updated_time") or (latest.updated_at if latest else None),
                    "relative_volume": technical["indicators"].get("relative_volume"),
                    "warning_badges": technical["warning_badges"] + fundamental["red_flags"][:2],
                    "near_support": technical["flags"]["near_support"],
                    "near_resistance": technical["flags"]["near_resistance"],
                    "near_52_week_high": technical["flags"]["near_52_week_high"],
                }
            )

        return {
            "indian_market_overview": self._market(rows, "IN"),
            "us_market_overview": self._market(rows, "US"),
            "watchlist_summary": {
                "total": len(rows),
                "bullish": sum(row["trend"] == "bullish" for row in rows),
                "bearish": sum(row["trend"] == "bearish" for row in rows),
                "sideways": sum(row["trend"] == "sideways" for row in rows),
                "research_only": True,
            },
            "top_trending_watchlist_stocks": sorted(rows, key=lambda row: row["technical_score"], reverse=True)[:5],
            "weak_watchlist_stocks": sorted(rows, key=lambda row: row["technical_score"])[:5],
            "high_volume_movers": sorted(rows, key=lambda row: row["relative_volume"] or 0, reverse=True)[:5],
            "stocks_near_52_week_high": [row for row in rows if row["near_52_week_high"]][:5],
            "stocks_near_support": [row for row in rows if row["near_support"]][:5],
            "stocks_near_resistance": [row for row in rows if row["near_resistance"]][:5],
            "risk_warning_cards": self._risk_cards(rows),
            "data_freshness_status": self._freshness(rows),
            "watchlist_rows": rows,
        }

    def _market(self, rows: list[dict], market: str) -> dict:
        scoped = [row for row in rows if row["market"] == market]
        avg_score = sum(row["technical_score"] for row in scoped) / len(scoped) if scoped else 0
        return {
            "market": "Indian market" if market == "IN" else "US market",
            "symbols": len(scoped),
            "bullish": sum(row["trend"] == "bullish" for row in scoped),
            "bearish": sum(row["trend"] == "bearish" for row in scoped),
            "sideways": sum(row["trend"] == "sideways" for row in scoped),
            "average_technical_score": round(avg_score, 1),
            "label": "Research Only",
        }

    def _setup_status(self, technical: dict, fundamental: dict) -> str:
        if technical["flags"]["data_insufficient"]:
            return "Data Insufficient"
        if technical["risk_level"] == "high" or fundamental["scores"]["risk_score"] > 70:
            return "Risk Warning"
        if technical["technical_score"] >= 65:
            return "Watchlist Idea"
        if technical["technical_score"] < 40:
            return "No Clear Setup"
        return "Manual Review"

    def _risk_cards(self, rows: list[dict]) -> list[dict]:
        warnings = []
        for row in rows:
            if row["risk_score"] >= 70:
                warnings.append({"symbol": row["symbol"], "label": "Risk Warning", "message": "High rule-based risk score."})
            elif row["warning_badges"]:
                warnings.append({"symbol": row["symbol"], "label": "Manual Review", "message": ", ".join(row["warning_badges"][:3])})
        return warnings[:6]

    def _freshness(self, rows: list[dict]) -> dict:
        stale = 0
        missing = 0
        latest = None
        for row in rows:
            updated = row["data_updated_time"]
            if updated is None:
                missing += 1
                continue
            if latest is None or updated > latest:
                latest = updated
            normalized = updated.replace(tzinfo=timezone.utc) if updated.tzinfo is None else updated
            age_hours = (datetime.now(timezone.utc) - normalized).total_seconds() / 3600
            if age_hours > 48:
                stale += 1
        status = "fresh" if stale == 0 and missing == 0 and rows else "stale" if stale else "missing data"
        return {"status": status, "stale_symbols": stale, "missing_symbols": missing, "latest_update": latest}
