from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import get_settings
from app.data_providers.base import (
    BaseDataProvider,
    CandleData,
    DataProviderError,
    DataProviderNotConfiguredError,
    DataProviderRateLimitError,
    DataProviderSymbolNotFoundError,
    FundamentalsData,
    LatestPriceData,
    MetadataData,
    ProviderCapabilities,
    SymbolQuery,
)


class TwelveDataProvider(BaseDataProvider):
    name = "twelve_data"
    implemented = True
    capabilities = ProviderCapabilities(
        fundamentals=False,
        rate_limit_notes="Twelve Data free tiers are rate-limited. TrueTrader caches responses to reduce calls.",
    )
    base_url = "https://api.twelvedata.com"

    _interval_map = {
        "daily": "1day",
        "weekly": "1week",
        "monthly": "1month",
    }

    def __init__(self) -> None:
        self.settings = get_settings()
        if not self.settings.twelve_data_api_key:
            raise DataProviderNotConfiguredError("TWELVE_DATA_API_KEY is missing; Twelve Data is disabled.")

    def _request(self, endpoint: str, params: dict[str, Any]) -> Any:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        try:
            response = httpx.get(
                url,
                params={**params, "apikey": self.settings.twelve_data_api_key},
                timeout=self.settings.provider_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise DataProviderError(f"Twelve Data request failed: {exc}") from exc

        if response.status_code == 429:
            raise DataProviderRateLimitError("Twelve Data rate limit exceeded. Wait before refreshing again.")
        if response.status_code >= 500:
            raise DataProviderError("Twelve Data server error. Try again later.")
        if response.status_code >= 400:
            raise DataProviderError(f"Twelve Data returned HTTP {response.status_code}: {response.text[:160]}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise DataProviderError("Twelve Data returned non-JSON data.") from exc

        if isinstance(payload, dict) and payload.get("status") == "error":
            message = str(payload.get("message") or "Twelve Data returned an error.")
            if "api key" in message.lower() or "apikey" in message.lower():
                raise DataProviderNotConfiguredError(message)
            if "limit" in message.lower() or "credits" in message.lower():
                raise DataProviderRateLimitError(message)
            raise DataProviderError(message)
        return payload

    def _symbol(self, query: SymbolQuery) -> str:
        return query.provider_symbol.strip().upper()

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        if value in (None, "", "None"):
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _safe_int(value: Any) -> int | None:
        if value in (None, "", "None"):
            return None
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _outputsize(period: str) -> int:
        period = period.lower().strip()
        if period.endswith("mo"):
            return max(30, int(period[:-2] or 1) * 23)
        if period.endswith("y"):
            return max(260, int(period[:-1] or 1) * 260)
        return 500

    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        interval = self._interval_map.get(timeframe)
        if not interval:
            raise DataProviderError(f"Unsupported timeframe: {timeframe}")
        payload = self._request(
            "time_series",
            {
                "symbol": self._symbol(query),
                "interval": interval,
                "outputsize": self._outputsize(period),
                "order": "ASC",
            },
        )
        values = payload.get("values") if isinstance(payload, dict) else None
        if not isinstance(values, list) or not values:
            raise DataProviderSymbolNotFoundError(f"Twelve Data returned no time series for {self._symbol(query)}.")
        candles = []
        for row in values:
            if not isinstance(row, dict) or not row.get("datetime"):
                continue
            try:
                candle_date = date.fromisoformat(str(row["datetime"])[:10])
            except ValueError:
                continue
            close = self._safe_float(row.get("close"))
            candles.append(
                CandleData(
                    date=candle_date,
                    open=self._safe_float(row.get("open")),
                    high=self._safe_float(row.get("high")),
                    low=self._safe_float(row.get("low")),
                    close=close,
                    adjusted_close=close,
                    volume=self._safe_int(row.get("volume")),
                    is_adjusted=adjusted,
                )
            )
        candles.sort(key=lambda item: item.date)
        return candles

    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        payload = self._request("quote", {"symbol": self._symbol(query)})
        if not isinstance(payload, dict):
            raise DataProviderSymbolNotFoundError(f"Twelve Data returned no quote for {self._symbol(query)}.")
        price = self._safe_float(payload.get("close") or payload.get("price"))
        previous_close = self._safe_float(payload.get("previous_close"))
        change = self._safe_float(payload.get("change"))
        change_percent = self._safe_float(payload.get("percent_change"))
        if price is None:
            raise DataProviderSymbolNotFoundError(f"Twelve Data returned no price for {self._symbol(query)}.")
        return LatestPriceData(
            price=price,
            previous_close=previous_close,
            price_change=change,
            change_percent=change_percent,
            currency=payload.get("currency"),
            as_of=datetime.now(timezone.utc),
        )

    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        payload = self._request("profile", {"symbol": self._symbol(query)})
        if not isinstance(payload, dict):
            raise DataProviderSymbolNotFoundError(f"Twelve Data returned no profile for {self._symbol(query)}.")
        return MetadataData(
            name=payload.get("name") or payload.get("symbol"),
            exchange=payload.get("exchange"),
            currency=payload.get("currency"),
            sector=payload.get("sector"),
            industry=payload.get("industry"),
            raw=payload,
        )

    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        try:
            profile = self._request("profile", {"symbol": self._symbol(query)})
        except DataProviderError:
            profile = {}
        if not isinstance(profile, dict) or not profile:
            return FundamentalsData(raw={"warning": "Twelve Data fundamentals unavailable on this tier."})
        return FundamentalsData(raw={"profile": profile, "warning": "Twelve Data fundamentals unavailable on this tier."})
