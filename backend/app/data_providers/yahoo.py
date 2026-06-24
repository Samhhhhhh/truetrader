from datetime import datetime, timezone
import math
import time
from typing import Any, Callable, TypeVar

from app.core.config import get_settings
from app.data_providers.base import (
    BaseDataProvider,
    CandleData,
    DataProviderError,
    DataProviderRateLimitError,
    DataProviderSymbolNotFoundError,
    FundamentalsData,
    LatestPriceData,
    MetadataData,
    ProviderCapabilities,
    SymbolQuery,
)

T = TypeVar("T")


class YahooFinanceProvider(BaseDataProvider):
    name = "yahoo"
    implemented = True
    capabilities = ProviderCapabilities(
        rate_limit_notes=(
            "Yahoo Finance via yfinance is free and convenient, but it can be delayed, "
            "rate-limited, adjusted by Yahoo, or unavailable for some Indian instruments."
        )
    )

    _interval_map = {
        "daily": "1d",
        "weekly": "1wk",
        "monthly": "1mo",
    }

    def __init__(self) -> None:
        self.settings = get_settings()
        self._last_request_at = 0.0

    def _rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        wait_for = self.settings.provider_min_interval_seconds - elapsed
        if wait_for > 0:
            time.sleep(wait_for)
        self._last_request_at = time.monotonic()

    def _retry(self, operation: Callable[[], T]) -> T:
        last_error: Exception | None = None
        for attempt in range(1, self.settings.provider_retry_attempts + 1):
            try:
                self._rate_limit()
                return operation()
            except DataProviderRateLimitError:
                raise
            except Exception as exc:  # yfinance raises several network/library exception types.
                message = str(exc)
                if "Too Many Requests" in message or "rate limit" in message.lower():
                    raise DataProviderRateLimitError(message) from exc
                last_error = exc
                if attempt < self.settings.provider_retry_attempts:
                    time.sleep(self.settings.provider_retry_backoff_seconds * attempt)
        raise DataProviderError(str(last_error) if last_error else "Unknown provider failure")

    def _ticker(self, provider_symbol: str):
        try:
            import yfinance as yf
        except ImportError as exc:
            raise DataProviderError("yfinance is not installed. Install backend requirements first.") from exc
        return yf.Ticker(provider_symbol)

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        if value is None:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if math.isnan(number) or math.isinf(number):
            return None
        return number

    @staticmethod
    def _safe_int(value: Any) -> int | None:
        if value is None:
            return None
        try:
            if math.isnan(float(value)):
                return None
            return int(value)
        except (TypeError, ValueError):
            return None

    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        if timeframe not in self._interval_map:
            raise DataProviderError(f"Unsupported timeframe: {timeframe}")

        def operation() -> list[CandleData]:
            ticker = self._ticker(query.provider_symbol)
            frame = ticker.history(
                period=period,
                interval=self._interval_map[timeframe],
                auto_adjust=adjusted,
                actions=False,
                timeout=self.settings.provider_timeout_seconds,
            )
            if frame is None or frame.empty:
                raise DataProviderSymbolNotFoundError(f"No candle data returned for {query.provider_symbol}")

            candles: list[CandleData] = []
            for index, row in frame.iterrows():
                candle_date = index.date() if hasattr(index, "date") else index
                adjusted_close = self._safe_float(row.get("Adj Close"))
                candles.append(
                    CandleData(
                        date=candle_date,
                        open=self._safe_float(row.get("Open")),
                        high=self._safe_float(row.get("High")),
                        low=self._safe_float(row.get("Low")),
                        close=self._safe_float(row.get("Close")),
                        adjusted_close=adjusted_close,
                        volume=self._safe_int(row.get("Volume")),
                        is_adjusted=adjusted,
                    )
                )
            return candles

        return self._retry(operation)

    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        def operation() -> LatestPriceData:
            ticker = self._ticker(query.provider_symbol)
            fast_info = getattr(ticker, "fast_info", {}) or {}
            price = self._safe_float(fast_info.get("last_price") or fast_info.get("lastPrice"))
            previous_close = self._safe_float(
                fast_info.get("previous_close")
                or fast_info.get("previousClose")
                or fast_info.get("regular_market_previous_close")
            )
            currency = fast_info.get("currency")

            if price is None:
                frame = ticker.history(period="5d", interval="1d", auto_adjust=False, actions=False)
                if frame is None or frame.empty:
                    raise DataProviderSymbolNotFoundError(f"No latest price returned for {query.provider_symbol}")
                price = self._safe_float(frame.iloc[-1].get("Close"))
                if len(frame.index) >= 2:
                    previous_close = self._safe_float(frame.iloc[-2].get("Close"))

            price_change = None
            change_percent = None
            if price is not None and previous_close not in (None, 0):
                price_change = price - previous_close
                change_percent = (price_change / previous_close) * 100

            return LatestPriceData(
                price=price,
                previous_close=previous_close,
                price_change=price_change,
                change_percent=change_percent,
                currency=currency,
                as_of=datetime.now(timezone.utc),
            )

        return self._retry(operation)

    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        def operation() -> MetadataData:
            ticker = self._ticker(query.provider_symbol)
            info = ticker.get_info() or {}
            return MetadataData(
                name=info.get("longName") or info.get("shortName") or info.get("quoteType"),
                exchange=info.get("exchange") or info.get("fullExchangeName"),
                currency=info.get("currency"),
                sector=info.get("sector"),
                industry=info.get("industry"),
                raw=info,
            )

        return self._retry(operation)

    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        def operation() -> FundamentalsData:
            ticker = self._ticker(query.provider_symbol)
            info = ticker.get_info() or {}
            return FundamentalsData(
                market_cap=self._safe_float(info.get("marketCap")),
                trailing_pe=self._safe_float(info.get("trailingPE")),
                forward_pe=self._safe_float(info.get("forwardPE")),
                price_to_book=self._safe_float(info.get("priceToBook")),
                dividend_yield=self._safe_float(info.get("dividendYield")),
                beta=self._safe_float(info.get("beta")),
                raw=info,
            )

        return self._retry(operation)
