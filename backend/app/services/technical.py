from __future__ import annotations

from datetime import datetime
from math import isfinite

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Candle, Symbol


def finite(value) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def rounded(value: float | None) -> float | None:
    return round(value, 2) if value is not None else None


class TechnicalAnalyzer:
    def __init__(self, db: Session) -> None:
        self.db = db

    def analyze(self, symbol_ref: str, market: str | None = None) -> dict:
        symbol = self.resolve_symbol(symbol_ref, market)
        return self.analyze_symbol(symbol)

    def resolve_symbol(self, symbol_ref: str, market: str | None = None) -> Symbol:
        if symbol_ref.isdigit():
            symbol = self.db.get(Symbol, int(symbol_ref))
        else:
            statement = select(Symbol).where(Symbol.ticker == symbol_ref.upper())
            if market:
                statement = statement.where(Symbol.market == market.upper())
            symbol = self.db.scalar(statement.order_by(Symbol.market))
        if symbol is None:
            raise ValueError("Symbol not found.")
        return symbol

    def analyze_symbol(self, symbol: Symbol) -> dict:
        candles = list(
            self.db.scalars(
                select(Candle)
                .where(Candle.symbol_id == symbol.id, Candle.timeframe == "daily")
                .order_by(Candle.date.asc())
            )
        )
        frame = self._frame(candles)
        if len(frame) < 30:
            return self._insufficient(symbol, len(frame), candles[-1].updated_at if candles else None)

        frame = self._with_indicators(frame)
        latest = frame.iloc[-1]
        close = finite(latest.get("close"))
        sma20 = finite(latest.get("sma20"))
        sma50 = finite(latest.get("sma50"))
        sma100 = finite(latest.get("sma100"))
        sma200 = finite(latest.get("sma200"))
        ema20 = finite(latest.get("ema20"))
        rsi = finite(latest.get("rsi14"))
        macd_histogram = finite(latest.get("macd_histogram"))
        atr = finite(latest.get("atr14"))
        volume_ma20 = finite(latest.get("volume_ma20"))
        relative_volume = finite(latest.get("relative_volume"))
        week_high = finite(frame["close"].tail(252).max())
        week_low = finite(frame["close"].tail(252).min())
        support_levels = self._levels(frame, "support")
        resistance_levels = self._levels(frame, "resistance")

        trend = self._trend(close, sma20, sma50, sma200)
        support_near = self._near_level(close, support_levels, pct=2.0)
        resistance_near = self._near_level(close, resistance_levels, pct=2.0)
        breakout_status = self._breakout_status(close, resistance_levels, relative_volume)
        pullback_status = self._pullback_status(trend, close, ema20, sma50, support_near, rsi)
        atr_percent = (atr / close * 100) if close and atr else None
        momentum_score = self._momentum_score(close, sma20, sma50, rsi, macd_histogram)
        volume_score = self._volume_score(relative_volume)
        volatility_score = clamp((atr_percent or 8.0) * 8.0)
        trend_strength_score = self._trend_strength_score(trend, close, sma50, sma200)
        technical_score = clamp(
            trend_strength_score * 0.38
            + momentum_score * 0.32
            + volume_score * 0.18
            + (100 - volatility_score) * 0.12
        )
        risk_score = clamp(volatility_score * 0.55 + (100 - trend_strength_score) * 0.35 + self._extension_risk(close, ema20))
        risk_level = "low" if risk_score < 35 else "medium" if risk_score < 65 else "high"
        warning_badges = self._warnings(trend, close, ema20, relative_volume, volatility_score, technical_score)
        distance_high = ((close - week_high) / week_high * 100) if close and week_high else None
        distance_low = ((close - week_low) / week_low * 100) if close and week_low else None

        return {
            "symbol": symbol.ticker,
            "name": symbol.name,
            "market": symbol.market,
            "asset_type": symbol.asset_type,
            "latest_close": rounded(close),
            "data_points": len(frame),
            "data_updated_time": candles[-1].updated_at if candles else None,
            "trend": trend,
            "moving_average_structure": self._moving_average_structure(close, sma20, sma50, sma100, sma200),
            "momentum_score": round(momentum_score, 1),
            "volume_score": round(volume_score, 1),
            "volatility_score": round(volatility_score, 1),
            "trend_strength_score": round(trend_strength_score, 1),
            "technical_score": round(technical_score, 1),
            "risk_score": round(risk_score, 1),
            "risk_level": risk_level,
            "support_levels": support_levels,
            "resistance_levels": resistance_levels,
            "breakout_status": breakout_status,
            "pullback_status": pullback_status,
            "warning_badges": warning_badges,
            "explanation": self._explanation(symbol, trend, technical_score, risk_level, support_near, resistance_near),
            "indicators": {
                "sma20": rounded(sma20),
                "sma50": rounded(sma50),
                "sma100": rounded(sma100),
                "sma200": rounded(sma200),
                "ema9": rounded(finite(latest.get("ema9"))),
                "ema20": rounded(ema20),
                "ema50": rounded(finite(latest.get("ema50"))),
                "rsi14": rounded(rsi),
                "macd": rounded(finite(latest.get("macd"))),
                "macd_signal": rounded(finite(latest.get("macd_signal"))),
                "macd_histogram": rounded(macd_histogram),
                "bollinger_upper": rounded(finite(latest.get("bb_upper"))),
                "bollinger_middle": rounded(finite(latest.get("bb_middle"))),
                "bollinger_lower": rounded(finite(latest.get("bb_lower"))),
                "atr14": rounded(atr),
                "volume_ma20": rounded(volume_ma20),
                "relative_volume": rounded(relative_volume),
                "week_52_high": rounded(week_high),
                "week_52_low": rounded(week_low),
                "distance_from_52_week_high_pct": rounded(distance_high),
                "distance_from_52_week_low_pct": rounded(distance_low),
            },
            "flags": {
                "near_support": bool(support_near),
                "near_resistance": bool(resistance_near),
                "near_52_week_high": bool(distance_high is not None and distance_high >= -5),
                "high_relative_volume": bool(relative_volume is not None and relative_volume >= 1.5),
                "overextended": "overextended" in warning_badges,
                "data_insufficient": len(frame) < 200,
            },
        }

    def _frame(self, candles: list[Candle]) -> pd.DataFrame:
        frame = pd.DataFrame(
            {
                "date": [c.date for c in candles],
                "open": [c.open for c in candles],
                "high": [c.high for c in candles],
                "low": [c.low for c in candles],
                "close": [c.adjusted_close or c.close for c in candles],
                "volume": [c.volume for c in candles],
            }
        )
        return frame.dropna(subset=["close"]).reset_index(drop=True)

    def _with_indicators(self, frame: pd.DataFrame) -> pd.DataFrame:
        for window in (20, 50, 100, 200):
            frame[f"sma{window}"] = frame["close"].rolling(window).mean()
        for window in (9, 20, 50):
            frame[f"ema{window}"] = frame["close"].ewm(span=window, adjust=False).mean()
        delta = frame["close"].diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = -delta.clip(upper=0).rolling(14).mean()
        rs = gain / loss.replace(0, pd.NA)
        frame["rsi14"] = 100 - (100 / (1 + rs))
        ema12 = frame["close"].ewm(span=12, adjust=False).mean()
        ema26 = frame["close"].ewm(span=26, adjust=False).mean()
        frame["macd"] = ema12 - ema26
        frame["macd_signal"] = frame["macd"].ewm(span=9, adjust=False).mean()
        frame["macd_histogram"] = frame["macd"] - frame["macd_signal"]
        frame["bb_middle"] = frame["close"].rolling(20).mean()
        bb_std = frame["close"].rolling(20).std()
        frame["bb_upper"] = frame["bb_middle"] + 2 * bb_std
        frame["bb_lower"] = frame["bb_middle"] - 2 * bb_std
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
        frame["volume_ma20"] = frame["volume"].rolling(20).mean()
        frame["relative_volume"] = frame["volume"] / frame["volume_ma20"].replace(0, pd.NA)
        return frame

    def _trend(self, close, sma20, sma50, sma200) -> str:
        if close and sma20 and sma50 and sma200 and close > sma20 > sma50 > sma200:
            return "bullish"
        if close and sma20 and sma50 and sma200 and close < sma20 < sma50 < sma200:
            return "bearish"
        if close and sma50 and sma200 and close > sma50 and sma50 > sma200:
            return "bullish"
        if close and sma50 and sma200 and close < sma50 and sma50 < sma200:
            return "bearish"
        return "sideways"

    def _moving_average_structure(self, close, sma20, sma50, sma100, sma200) -> str:
        values = [close, sma20, sma50, sma100, sma200]
        if all(v is not None for v in values) and close > sma20 > sma50 > sma100 > sma200:
            return "stacked bullish"
        if all(v is not None for v in values) and close < sma20 < sma50 < sma100 < sma200:
            return "stacked bearish"
        if close and sma50 and sma200 and close > sma200 and sma50 > sma200:
            return "constructive but mixed"
        if close and sma200 and close < sma200:
            return "below long-term trend"
        return "mixed"

    def _momentum_score(self, close, sma20, sma50, rsi, macd_histogram) -> float:
        score = 45.0
        if close and sma20 and close > sma20:
            score += 10
        if close and sma50 and close > sma50:
            score += 12
        if rsi is not None:
            if 45 <= rsi <= 65:
                score += 18
            elif 65 < rsi <= 75:
                score += 8
            elif rsi < 40:
                score -= 15
            elif rsi > 78:
                score -= 10
        if macd_histogram is not None:
            score += 10 if macd_histogram > 0 else -8
        return clamp(score)

    def _volume_score(self, relative_volume) -> float:
        if relative_volume is None:
            return 35.0
        if relative_volume >= 2:
            return 90.0
        if relative_volume >= 1.5:
            return 78.0
        if relative_volume >= 1:
            return 58.0
        return 32.0

    def _trend_strength_score(self, trend, close, sma50, sma200) -> float:
        if trend == "bullish":
            score = 72.0
            if close and sma50:
                score += min(15.0, max(0.0, (close - sma50) / sma50 * 100))
            if close and sma200:
                score += min(13.0, max(0.0, (close - sma200) / sma200 * 50))
            return clamp(score)
        if trend == "bearish":
            return 22.0
        return 48.0

    def _extension_risk(self, close, ema20) -> float:
        if not close or not ema20:
            return 10.0
        extension = (close - ema20) / ema20 * 100
        return clamp(extension * 2.5, 0.0, 25.0)

    def _levels(self, frame: pd.DataFrame, level_type: str) -> list[float]:
        recent = frame.tail(160).copy()
        if len(recent) < 20:
            return []
        if level_type == "support":
            candidates = list(recent["low"].rolling(5, center=True).min().dropna())
            candidates += [recent["low"].tail(20).min(), recent["low"].tail(50).min()]
        else:
            candidates = list(recent["high"].rolling(5, center=True).max().dropna())
            candidates += [recent["high"].tail(20).max(), recent["high"].tail(50).max()]
        close = finite(frame.iloc[-1].get("close"))
        unique = sorted({round(float(c), 2) for c in candidates if finite(c) is not None})
        if close:
            unique = sorted(unique, key=lambda value: abs(value - close))
        return unique[:4]

    def _near_level(self, close, levels: list[float], pct: float) -> float | None:
        if not close:
            return None
        for level in levels:
            if abs(close - level) / close * 100 <= pct:
                return level
        return None

    def _breakout_status(self, close, resistance_levels: list[float], relative_volume) -> str:
        if not close or not resistance_levels:
            return "data unavailable"
        nearest = min(resistance_levels, key=lambda level: abs(level - close))
        if close > nearest * 1.005 and (relative_volume or 0) >= 1.2:
            return "confirmed breakout for manual review"
        if close > nearest:
            return "price above resistance but volume confirmation is weak"
        if abs(close - nearest) / close * 100 <= 2:
            return "near resistance"
        return "no breakout"

    def _pullback_status(self, trend, close, ema20, sma50, support_near, rsi) -> str:
        if trend != "bullish" or not close:
            return "no bullish pullback"
        near_ma = any(level and abs(close - level) / close * 100 <= 2.5 for level in (ema20, sma50))
        if (near_ma or support_near) and (rsi is None or rsi < 70):
            return "constructive pullback for manual review"
        if rsi and rsi >= 70:
            return "pullback needed; momentum is extended"
        return "uptrend without pullback"

    def _warnings(self, trend, close, ema20, relative_volume, volatility_score, technical_score) -> list[str]:
        warnings: list[str] = []
        if close and ema20 and (close - ema20) / ema20 * 100 > 8:
            warnings.append("overextended")
        if relative_volume is not None and relative_volume < 0.75:
            warnings.append("weak volume")
        if volatility_score > 65:
            warnings.append("high volatility")
        if trend == "bearish" or technical_score < 40:
            warnings.append("poor trend")
        if volatility_score > 70 or technical_score < 35:
            warnings.append("risky setup")
        return warnings

    def _explanation(self, symbol: Symbol, trend: str, technical_score: float, risk_level: str, support, resistance) -> str:
        location = "near support" if support else "near resistance" if resistance else "not close to a key level"
        return (
            f"{symbol.ticker} is currently {trend} with a technical score of {technical_score:.1f}. "
            f"The setup is {location}, and the rule-based risk level is {risk_level}. "
            "This is research-only analysis for manual review."
        )

    def _insufficient(self, symbol: Symbol, count: int, updated_at: datetime | None) -> dict:
        return {
            "symbol": symbol.ticker,
            "name": symbol.name,
            "market": symbol.market,
            "asset_type": symbol.asset_type,
            "latest_close": None,
            "data_points": count,
            "data_updated_time": updated_at,
            "trend": "sideways",
            "moving_average_structure": "data unavailable",
            "momentum_score": 0.0,
            "volume_score": 0.0,
            "volatility_score": 100.0,
            "trend_strength_score": 0.0,
            "technical_score": 0.0,
            "risk_score": 100.0,
            "risk_level": "high",
            "support_levels": [],
            "resistance_levels": [],
            "breakout_status": "data unavailable",
            "pullback_status": "data unavailable",
            "warning_badges": ["data insufficient", "risky setup"],
            "explanation": "Data unavailable: refresh enough daily candles before technical analysis.",
            "indicators": {},
            "flags": {
                "near_support": False,
                "near_resistance": False,
                "near_52_week_high": False,
                "high_relative_volume": False,
                "overextended": False,
                "data_insufficient": True,
            },
        }
