from app.data_providers.base import BaseDataProvider, CandleData, FundamentalsData, LatestPriceData, MetadataData, SymbolQuery
from app.data_providers.cache import (
    ProviderResponseCache,
    deserialize_candles,
    deserialize_fundamentals,
    deserialize_latest,
    deserialize_metadata,
    serialize_candles,
    serialize_fundamentals,
    serialize_latest,
    serialize_metadata,
)


class CachedDataProvider(BaseDataProvider):
    def __init__(self, provider: BaseDataProvider) -> None:
        self.provider = provider
        self.name = provider.name
        self.capabilities = provider.capabilities
        self.cache = ProviderResponseCache()

    def _key(self, method: str, query: SymbolQuery, *parts: object) -> str:
        joined = "|".join(map(str, (self.provider.name, method, query.provider_symbol, query.market, query.asset_type, *parts)))
        return joined.lower()

    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        return self.cache.get_or_set(
            self._key("candles", query, timeframe, period, adjusted),
            lambda: self.provider.get_candles(query, timeframe=timeframe, period=period, adjusted=adjusted),
            serialize_candles,
            deserialize_candles,
        )

    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        return self.cache.get_or_set(
            self._key("latest", query),
            lambda: self.provider.get_latest_price(query),
            serialize_latest,
            deserialize_latest,
        )

    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        return self.cache.get_or_set(
            self._key("metadata", query),
            lambda: self.provider.get_metadata(query),
            serialize_metadata,
            deserialize_metadata,
        )

    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        return self.cache.get_or_set(
            self._key("fundamentals", query),
            lambda: self.provider.get_fundamentals(query),
            serialize_fundamentals,
            deserialize_fundamentals,
        )
