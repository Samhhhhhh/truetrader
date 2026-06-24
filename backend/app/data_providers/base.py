from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


class DataProviderError(Exception):
    """Base provider error that can be safely returned as an API warning."""


class DataProviderRateLimitError(DataProviderError):
    """Provider appears to be rate-limiting requests."""


class DataProviderNotConfiguredError(DataProviderError):
    """Provider needs an API key or configuration before use."""


class DataProviderSymbolNotFoundError(DataProviderError):
    """Provider returned no usable data for a symbol."""


@dataclass(frozen=True)
class ProviderCapabilities:
    daily: bool = True
    weekly: bool = True
    monthly: bool = True
    latest_price: bool = True
    metadata: bool = True
    fundamentals: bool = True
    rate_limit_notes: str = "Free data can be delayed, incomplete, or rate-limited."


@dataclass(frozen=True)
class SymbolQuery:
    symbol: str
    market: str
    asset_type: str
    provider_symbol: str


@dataclass(frozen=True)
class CandleData:
    date: date
    open: float | None
    high: float | None
    low: float | None
    close: float | None
    adjusted_close: float | None
    volume: int | None
    is_adjusted: bool = False


@dataclass(frozen=True)
class LatestPriceData:
    price: float | None
    previous_close: float | None
    price_change: float | None
    change_percent: float | None
    currency: str | None
    as_of: datetime | None


@dataclass(frozen=True)
class MetadataData:
    name: str | None = None
    exchange: str | None = None
    currency: str | None = None
    sector: str | None = None
    industry: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FundamentalsData:
    market_cap: float | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    price_to_book: float | None = None
    dividend_yield: float | None = None
    beta: float | None = None
    raw: dict[str, Any] = field(default_factory=dict)


class BaseDataProvider(ABC):
    name: str
    capabilities: ProviderCapabilities

    @abstractmethod
    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        raise NotImplementedError

    @abstractmethod
    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        raise NotImplementedError

    @abstractmethod
    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        raise NotImplementedError

    @abstractmethod
    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        raise NotImplementedError
