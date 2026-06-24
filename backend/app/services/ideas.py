from math import isfinite

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.disclaimer import NOT_FINANCIAL_ADVICE
from app.db.models import Candle, FundamentalSnapshot, Symbol, Watchlist, WatchlistItem


def _finite(value: float | None) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def _money_range(low: float | None, high: float | None, currency: str | None) -> str:
    if low is None or high is None:
        return "Not enough data for a reliable manual-review zone"
    prefix = "INR " if currency == "INR" else "$" if currency == "USD" else ""
    return f"{prefix}{low:,.2f} to {prefix}{high:,.2f}"


class IdeaService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def generate_ideas(self, watchlist_id: int | None = None) -> list[dict]:
        symbols = self._symbols_for_scope(watchlist_id)
        return [self._idea_for_symbol(symbol) for symbol in symbols]

    def _symbols_for_scope(self, watchlist_id: int | None) -> list[Symbol]:
        if watchlist_id is not None:
            return list(
                self.db.scalars(
                    select(Symbol)
                    .join(WatchlistItem)
                    .where(WatchlistItem.watchlist_id == watchlist_id)
                    .order_by(Symbol.market, Symbol.ticker)
                )
            )

        default_watchlist = self.db.scalar(select(Watchlist).where(Watchlist.name == "Core Watchlist"))
        if default_watchlist:
            return list(
                self.db.scalars(
                    select(Symbol)
                    .join(WatchlistItem)
                    .where(WatchlistItem.watchlist_id == default_watchlist.id)
                    .order_by(Symbol.market, Symbol.ticker)
                )
            )
        return list(self.db.scalars(select(Symbol).order_by(Symbol.market, Symbol.ticker)))

    def _idea_for_symbol(self, symbol: Symbol) -> dict:
        candles = list(
            self.db.scalars(
                select(Candle)
                .where(Candle.symbol_id == symbol.id, Candle.timeframe == "daily")
                .order_by(Candle.date.asc())
            )
        )
        if len(candles) < 30:
            return self._insufficient_data_idea(symbol, len(candles))

        frame = pd.DataFrame(
            {
                "date": [c.date for c in candles],
                "open": [c.open for c in candles],
                "high": [c.high for c in candles],
                "low": [c.low for c in candles],
                "close": [c.adjusted_close or c.close for c in candles],
                "volume": [c.volume for c in candles],
            }
        ).dropna(subset=["close"])
        if len(frame) < 30:
            return self._insufficient_data_idea(symbol, len(frame))

        frame["sma20"] = frame["close"].rolling(20).mean()
        frame["sma50"] = frame["close"].rolling(50).mean()
        frame["sma200"] = frame["close"].rolling(200).mean()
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
        frame["vol20"] = frame["volume"].rolling(20).mean()

        latest = frame.iloc[-1]
        close = _finite(latest.get("close"))
        sma20 = _finite(latest.get("sma20"))
        sma50 = _finite(latest.get("sma50"))
        sma200 = _finite(latest.get("sma200"))
        rsi = _finite(latest.get("rsi14"))
        atr = _finite(latest.get("atr14"))
        volume = _finite(latest.get("volume"))
        vol20 = _finite(latest.get("vol20"))

        bullish: list[str] = []
        bearish: list[str] = []
        setup_score = 35.0

        if close and sma20 and close > sma20:
            setup_score += 10
            bullish.append("Price is above the 20-day moving average.")
        elif sma20:
            bearish.append("Price is below the 20-day moving average.")

        if close and sma50 and close > sma50:
            setup_score += 15
            bullish.append("Price is above the 50-day moving average.")
        elif sma50:
            setup_score -= 8
            bearish.append("Price is below the 50-day moving average.")

        if sma50 and sma200 and sma50 > sma200:
            setup_score += 18
            bullish.append("Medium-term trend is above the 200-day trend filter.")
        elif sma50 and sma200:
            setup_score -= 12
            bearish.append("Medium-term trend is still below the 200-day trend filter.")

        if close and sma200 and close > sma200:
            setup_score += 12
            bullish.append("Price is above the long-term 200-day moving average.")
        elif sma200:
            setup_score -= 15
            bearish.append("Price is below the long-term 200-day moving average.")

        if rsi is not None:
            if 45 <= rsi <= 68:
                setup_score += 10
                bullish.append("RSI is constructive without being extremely extended.")
            elif rsi > 72:
                setup_score -= 6
                bearish.append("RSI is stretched; pullback risk is elevated.")
            elif rsi < 40:
                setup_score -= 8
                bearish.append("RSI shows weak momentum.")

        if volume and vol20 and volume > vol20 * 1.2:
            setup_score += 5
            bullish.append("Latest volume is above its 20-day average.")

        fundamentals = self.db.scalar(
            select(FundamentalSnapshot)
            .where(FundamentalSnapshot.symbol_id == symbol.id)
            .order_by(FundamentalSnapshot.as_of.desc())
        )
        if fundamentals and fundamentals.market_cap:
            bullish.append("Basic company fundamentals are available for review.")
        if fundamentals and fundamentals.trailing_pe and fundamentals.trailing_pe > 80:
            bearish.append("Trailing valuation appears expensive and needs extra scrutiny.")

        if not bullish:
            bullish.append("No strong bullish technical evidence is available yet.")
        if not bearish:
            bearish.append("No major rule-based technical risk was detected, but manual review is still required.")

        setup_score = max(0.0, min(100.0, setup_score))
        atr_percent = ((atr / close) * 100) if close and atr else 12.0
        risk_score = min(100.0, max(5.0, 25.0 + atr_percent * 3.0))
        if rsi and rsi > 72:
            risk_score = min(100.0, risk_score + 12.0)
        if close and sma200 and close < sma200:
            risk_score = min(100.0, risk_score + 18.0)

        idea_type = "watchlist"
        if setup_score >= 72 and close and sma50 and close > sma50:
            idea_type = "swing"
        if setup_score >= 68 and close and sma200 and close > sma200 and symbol.asset_type in {"stock", "etf"}:
            idea_type = "investing" if risk_score < 55 else idea_type
        if setup_score < 35:
            idea_type = "avoid"

        if close and atr:
            entry_low = close - atr * 0.35
            entry_high = close + atr * 0.2
            stop_low = close - atr * 1.9
            stop_high = close - atr * 1.45
            target_low = close + atr * 2.3
            target_high = close + atr * 3.2
            risk = close - ((stop_low + stop_high) / 2)
            reward = ((target_low + target_high) / 2) - close
            risk_reward = round(reward / risk, 2) if risk > 0 else None
        else:
            entry_low = entry_high = stop_low = stop_high = target_low = target_high = None
            risk_reward = None

        data_quality_warning = None
        if len(frame) < 200:
            data_quality_warning = f"Only {len(frame)} daily candles are stored; 200-day signals may be incomplete."
        elif frame["volume"].isna().tail(20).any():
            data_quality_warning = "Recent volume has missing values from the provider."

        invalidation = "Manual idea is invalid if price closes below the stop-loss review zone."
        if sma50:
            invalidation = f"Manual idea is invalid if price closes below the stop-loss review zone or the 50-day average near {sma50:,.2f}."

        return {
            "symbol": symbol.ticker,
            "market": symbol.market,
            "idea_type": idea_type,
            "setup_score": round(setup_score, 1),
            "risk_score": round(risk_score, 1),
            "entry_zone": _money_range(entry_low, entry_high, symbol.currency),
            "stop_loss_zone": _money_range(stop_low, stop_high, symbol.currency),
            "target_zone": _money_range(target_low, target_high, symbol.currency),
            "risk_reward": risk_reward,
            "bullish_reasons": bullish,
            "bearish_risks": bearish,
            "invalidation_condition": invalidation,
            "data_quality_warning": data_quality_warning,
            "not_financial_advice_disclaimer": NOT_FINANCIAL_ADVICE,
        }

    def _insufficient_data_idea(self, symbol: Symbol, candle_count: int) -> dict:
        return {
            "symbol": symbol.ticker,
            "market": symbol.market,
            "idea_type": "watchlist",
            "setup_score": 0.0,
            "risk_score": 100.0,
            "entry_zone": "Not enough data for a reliable manual-review zone",
            "stop_loss_zone": "Not enough data for a reliable manual-review zone",
            "target_zone": "Not enough data for a reliable manual-review zone",
            "risk_reward": None,
            "bullish_reasons": ["Add/refresh more historical data before evaluating this symbol."],
            "bearish_risks": ["Stored data is insufficient for honest technical validation."],
            "invalidation_condition": "No setup is valid until enough historical data is available.",
            "data_quality_warning": f"Only {candle_count} daily candles are stored.",
            "not_financial_advice_disclaimer": NOT_FINANCIAL_ADVICE,
        }
