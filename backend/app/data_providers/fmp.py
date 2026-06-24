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


class FinancialModelingPrepProvider(BaseDataProvider):
    name = "financial_modeling_prep"
    implemented = True
    capabilities = ProviderCapabilities(
        rate_limit_notes="FMP free/low-cost tiers can be rate-limited. Responses are cached by TrueTrader to reduce usage."
    )
    base_url = "https://financialmodelingprep.com/stable"

    def __init__(self) -> None:
        self.settings = get_settings()
        if not self.settings.fmp_api_key:
            raise DataProviderNotConfiguredError("FMP_API_KEY is missing; Financial Modeling Prep is disabled.")

    def _request(self, endpoint: str, params: dict[str, Any]) -> Any:
        query = {**params, "apikey": self.settings.fmp_api_key}
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        try:
            response = httpx.get(url, params=query, timeout=self.settings.provider_timeout_seconds)
        except httpx.HTTPError as exc:
            raise DataProviderError(f"FMP request failed: {exc}") from exc

        if response.status_code == 403:
            raise DataProviderNotConfiguredError("FMP rejected the request. Check FMP_API_KEY in backend .env.")
        if response.status_code == 429:
            raise DataProviderRateLimitError("FMP rate limit exceeded. Wait before refreshing again.")
        if response.status_code >= 500:
            raise DataProviderError("FMP server error. Try again later.")
        if response.status_code >= 400:
            raise DataProviderError(f"FMP returned HTTP {response.status_code}: {response.text[:160]}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise DataProviderError("FMP returned non-JSON data.") from exc

        if isinstance(payload, dict):
            message = str(payload.get("Error Message") or payload.get("error") or payload.get("message") or "")
            if message:
                if "limit" in message.lower():
                    raise DataProviderRateLimitError(message)
                if "api key" in message.lower() or "invalid" in message.lower():
                    raise DataProviderNotConfiguredError(message)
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
    def _period_start(period: str) -> date | None:
        today = date.today()
        period = period.lower().strip()
        if period.endswith("mo"):
            months = int(period[:-2] or 0)
            return today - timedelta(days=months * 31)
        if period.endswith("y"):
            years = int(period[:-1] or 0)
            return today - timedelta(days=years * 366)
        return None

    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        payload = self._request("historical-price-eod/full", {"symbol": self._symbol(query)})
        rows = payload.get("historical") if isinstance(payload, dict) else payload
        if not isinstance(rows, list) or not rows:
            raise DataProviderSymbolNotFoundError(f"FMP returned no historical EOD data for {self._symbol(query)}.")

        start = self._period_start(period)
        candles = []
        for row in rows:
            if not isinstance(row, dict) or not row.get("date"):
                continue
            try:
                candle_date = date.fromisoformat(str(row["date"])[:10])
            except ValueError:
                continue
            if start and candle_date < start:
                continue
            close = self._safe_float(row.get("close"))
            candles.append(
                CandleData(
                    date=candle_date,
                    open=self._safe_float(row.get("open")),
                    high=self._safe_float(row.get("high")),
                    low=self._safe_float(row.get("low")),
                    close=close,
                    adjusted_close=self._safe_float(row.get("adjClose") or row.get("adj_close") or close),
                    volume=self._safe_int(row.get("volume")),
                    is_adjusted=adjusted,
                )
            )
        candles.sort(key=lambda item: item.date)
        if timeframe == "daily":
            return candles
        if timeframe in {"weekly", "monthly"}:
            return self._aggregate(candles, timeframe)
        raise DataProviderError(f"Unsupported timeframe: {timeframe}")

    def _aggregate(self, candles: list[CandleData], timeframe: str) -> list[CandleData]:
        grouped: dict[tuple[int, int], list[CandleData]] = {}
        for candle in candles:
            key = candle.date.isocalendar()[:2] if timeframe == "weekly" else (candle.date.year, candle.date.month)
            grouped.setdefault((int(key[0]), int(key[1])), []).append(candle)
        aggregated = []
        for rows in grouped.values():
            rows.sort(key=lambda item: item.date)
            volumes = [item.volume or 0 for item in rows]
            highs = [item.high for item in rows if item.high is not None]
            lows = [item.low for item in rows if item.low is not None]
            aggregated.append(
                CandleData(
                    date=rows[-1].date,
                    open=rows[0].open,
                    high=max(highs) if highs else None,
                    low=min(lows) if lows else None,
                    close=rows[-1].close,
                    adjusted_close=rows[-1].adjusted_close,
                    volume=sum(volumes) if volumes else None,
                    is_adjusted=rows[-1].is_adjusted,
                )
            )
        aggregated.sort(key=lambda item: item.date)
        return aggregated

    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        payload = self._request("quote", {"symbol": self._symbol(query)})
        rows = payload if isinstance(payload, list) else [payload]
        row = rows[0] if rows and isinstance(rows[0], dict) else {}
        price = self._safe_float(row.get("price") or row.get("lastPrice"))
        previous_close = self._safe_float(row.get("previousClose") or row.get("prevClose"))
        change = self._safe_float(row.get("change"))
        change_percent = self._safe_float(row.get("changesPercentage") or row.get("changePercentage"))
        if price is None:
            raise DataProviderSymbolNotFoundError(f"FMP returned no quote for {self._symbol(query)}.")
        if change is None and price is not None and previous_close not in (None, 0):
            change = price - previous_close
        if change_percent is None and change is not None and previous_close not in (None, 0):
            change_percent = change / previous_close * 100
        return LatestPriceData(
            price=price,
            previous_close=previous_close,
            price_change=change,
            change_percent=change_percent,
            currency=row.get("currency"),
            as_of=datetime.now(timezone.utc),
        )

    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        payload = self._request("profile", {"symbol": self._symbol(query)})
        rows = payload if isinstance(payload, list) else [payload]
        row = rows[0] if rows and isinstance(rows[0], dict) else {}
        if not row:
            raise DataProviderSymbolNotFoundError(f"FMP returned no profile for {self._symbol(query)}.")
        return MetadataData(
            name=row.get("companyName") or row.get("company_name") or row.get("name"),
            exchange=row.get("exchangeShortName") or row.get("exchange"),
            currency=row.get("currency"),
            sector=row.get("sector"),
            industry=row.get("industry"),
            raw=row,
        )

    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        profile = {}
        quote = {}
        statements: list[dict[str, Any]] = []
        try:
            profile_payload = self._request("profile", {"symbol": self._symbol(query)})
            profile_rows = profile_payload if isinstance(profile_payload, list) else [profile_payload]
            profile = profile_rows[0] if profile_rows and isinstance(profile_rows[0], dict) else {}
        except DataProviderError:
            profile = {}
        try:
            quote_payload = self._request("quote", {"symbol": self._symbol(query)})
            quote_rows = quote_payload if isinstance(quote_payload, list) else [quote_payload]
            quote = quote_rows[0] if quote_rows and isinstance(quote_rows[0], dict) else {}
        except DataProviderError:
            quote = {}
        try:
            income_payload = self._request("income-statement", {"symbol": self._symbol(query), "limit": 4})
            statements = income_payload if isinstance(income_payload, list) else []
        except DataProviderError:
            statements = []

        raw = {"profile": profile, "quote": quote, "income_statement": statements}
        raw.update(self._growth_metrics(statements))
        if not profile and not quote and not statements:
            raise DataProviderSymbolNotFoundError(f"FMP returned no fundamentals for {self._symbol(query)}.")
        return FundamentalsData(
            market_cap=self._safe_float(profile.get("mktCap") or quote.get("marketCap")),
            trailing_pe=self._safe_float(quote.get("pe") or profile.get("pe")),
            forward_pe=None,
            price_to_book=self._safe_float(profile.get("priceToBook") or quote.get("priceToBook")),
            dividend_yield=self._safe_float(profile.get("lastDiv")),
            beta=self._safe_float(profile.get("beta")),
            raw=raw,
        )

    def _growth_metrics(self, statements: list[dict[str, Any]]) -> dict[str, Any]:
        if len(statements) < 2:
            return {}
        latest, previous = statements[0], statements[1]
        return {
            "revenueGrowth": self._growth(latest.get("revenue"), previous.get("revenue")),
            "earningsGrowth": self._growth(latest.get("netIncome"), previous.get("netIncome")),
            "epsGrowth": self._growth(latest.get("eps"), previous.get("eps")),
            "profitMargins": self._margin(latest.get("netIncome"), latest.get("revenue")),
            "operatingMargins": self._margin(latest.get("operatingIncome"), latest.get("revenue")),
        }

    def _growth(self, latest: Any, previous: Any) -> float | None:
        latest_value = self._safe_float(latest)
        previous_value = self._safe_float(previous)
        if latest_value is None or previous_value in (None, 0):
            return None
        return (latest_value - previous_value) / abs(previous_value)

    def _margin(self, numerator: Any, denominator: Any) -> float | None:
        num = self._safe_float(numerator)
        den = self._safe_float(denominator)
        if num is None or den in (None, 0):
            return None
        return num / den
