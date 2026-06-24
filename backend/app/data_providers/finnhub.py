from __future__ import annotations

from datetime import datetime, timezone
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


class FinnhubProvider(BaseDataProvider):
    name = "finnhub"
    implemented = True
    capabilities = ProviderCapabilities(
        daily=False,
        weekly=False,
        monthly=False,
        latest_price=True,
        metadata=True,
        fundamentals=True,
        rate_limit_notes="Finnhub free tiers are rate-limited. TrueTrader caches responses to reduce calls.",
    )
    base_url = "https://finnhub.io/api/v1"

    def __init__(self) -> None:
        self.settings = get_settings()
        if not self.settings.finnhub_api_key:
            raise DataProviderNotConfiguredError("FINNHUB_API_KEY is missing; Finnhub is disabled.")

    def _request(self, endpoint: str, params: dict[str, Any]) -> Any:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        try:
            response = httpx.get(
                url,
                params={**params, "token": self.settings.finnhub_api_key},
                timeout=self.settings.provider_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise DataProviderError(f"Finnhub request failed: {exc}") from exc

        if response.status_code in {401, 403}:
            raise DataProviderNotConfiguredError("Finnhub rejected the request. Check FINNHUB_API_KEY in backend .env.")
        if response.status_code == 429:
            raise DataProviderRateLimitError("Finnhub rate limit exceeded. Wait before refreshing again.")
        if response.status_code >= 500:
            raise DataProviderError("Finnhub server error. Try again later.")
        if response.status_code >= 400:
            raise DataProviderError(f"Finnhub returned HTTP {response.status_code}: {response.text[:160]}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise DataProviderError("Finnhub returned non-JSON data.") from exc
        if isinstance(payload, dict) and payload.get("error"):
            message = str(payload["error"])
            if "limit" in message.lower():
                raise DataProviderRateLimitError(message)
            raise DataProviderError(message)
        return payload

    def _symbol(self, query: SymbolQuery) -> str:
        return query.provider_symbol.strip().upper()

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        if value in (None, "", "None", 0):
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        raise DataProviderError(
            "Finnhub candle history is not enabled in this lowest-cost build. Use yfinance, FMP, or Twelve Data for candles."
        )

    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        payload = self._request("quote", {"symbol": self._symbol(query)})
        if not isinstance(payload, dict):
            raise DataProviderSymbolNotFoundError(f"Finnhub returned no quote for {self._symbol(query)}.")
        price = self._safe_float(payload.get("c"))
        previous_close = self._safe_float(payload.get("pc"))
        change = (price - previous_close) if price is not None and previous_close not in (None, 0) else None
        change_percent = (change / previous_close * 100) if change is not None and previous_close not in (None, 0) else None
        if price is None:
            raise DataProviderSymbolNotFoundError(f"Finnhub returned no price for {self._symbol(query)}.")
        return LatestPriceData(
            price=price,
            previous_close=previous_close,
            price_change=change,
            change_percent=change_percent,
            currency=None,
            as_of=datetime.now(timezone.utc),
        )

    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        payload = self._request("stock/profile2", {"symbol": self._symbol(query)})
        if not isinstance(payload, dict) or not payload:
            raise DataProviderSymbolNotFoundError(f"Finnhub returned no profile for {self._symbol(query)}.")
        return MetadataData(
            name=payload.get("name") or payload.get("ticker"),
            exchange=payload.get("exchange"),
            currency=payload.get("currency"),
            sector=payload.get("finnhubIndustry"),
            industry=payload.get("finnhubIndustry"),
            raw=payload,
        )

    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        metric = {}
        profile = {}
        try:
            metric_payload = self._request("stock/metric", {"symbol": self._symbol(query), "metric": "all"})
            metric = metric_payload.get("metric", {}) if isinstance(metric_payload, dict) else {}
        except DataProviderError:
            metric = {}
        try:
            profile = self._request("stock/profile2", {"symbol": self._symbol(query)})
            profile = profile if isinstance(profile, dict) else {}
        except DataProviderError:
            profile = {}
        if not metric and not profile:
            raise DataProviderSymbolNotFoundError(f"Finnhub returned no fundamentals for {self._symbol(query)}.")
        raw = {"metric": metric, "profile": profile}
        return FundamentalsData(
            market_cap=self._safe_float(profile.get("marketCapitalization")),
            trailing_pe=self._safe_float(metric.get("peNormalizedAnnual") or metric.get("peBasicExclExtraTTM")),
            forward_pe=None,
            price_to_book=self._safe_float(metric.get("pbAnnual") or metric.get("pbQuarterly")),
            dividend_yield=self._safe_float(metric.get("dividendYieldIndicatedAnnual")),
            beta=self._safe_float(metric.get("beta")),
            raw=raw,
        )
