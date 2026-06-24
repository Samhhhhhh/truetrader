from app.data_providers.base import (
    BaseDataProvider,
    CandleData,
    DataProviderNotConfiguredError,
    FundamentalsData,
    LatestPriceData,
    MetadataData,
    ProviderCapabilities,
    SymbolQuery,
)


class NotConfiguredProvider(BaseDataProvider):
    name = "not-configured"
    implemented = False
    capabilities = ProviderCapabilities()

    def _not_configured(self) -> None:
        raise DataProviderNotConfiguredError(
            f"{self.name} provider is a placeholder. Add API-key configuration before enabling it."
        )

    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        self._not_configured()

    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        self._not_configured()

    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        self._not_configured()

    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        self._not_configured()


class FinancialModelingPrepProvider(NotConfiguredProvider):
    name = "financial_modeling_prep"


class TwelveDataProvider(NotConfiguredProvider):
    name = "twelve_data"


class AlphaVantageProvider(NotConfiguredProvider):
    name = "alpha_vantage"


class FinnhubProvider(NotConfiguredProvider):
    name = "finnhub"


class ExchangeRateProvider(NotConfiguredProvider):
    name = "exchange_rate"
    capabilities = ProviderCapabilities(
        daily=False,
        weekly=False,
        monthly=False,
        latest_price=False,
        metadata=False,
        fundamentals=False,
        rate_limit_notes="ExchangeRate-API is reserved for future currency conversion context, not market quotes.",
    )


class SecEdgarProvider(NotConfiguredProvider):
    name = "sec_edgar"
    capabilities = ProviderCapabilities(
        daily=False,
        weekly=False,
        monthly=False,
        latest_price=False,
        metadata=True,
        fundamentals=True,
        rate_limit_notes="SEC EDGAR is free and keyless for US filing/fundamental research, but this integration is a placeholder.",
    )

    def _not_configured(self) -> None:
        raise DataProviderNotConfiguredError(
            "sec_edgar provider is keyless but not implemented yet. Showing data unavailable instead of faking filings."
        )
