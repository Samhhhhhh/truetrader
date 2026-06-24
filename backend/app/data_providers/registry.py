from app.data_providers.base import BaseDataProvider, DataProviderError
from app.data_providers.cached import CachedDataProvider
from app.data_providers.finnhub import FinnhubProvider
from app.data_providers.fmp import FinancialModelingPrepProvider
from app.data_providers.placeholders import (
    AlphaVantageProvider,
    ExchangeRateProvider,
    SecEdgarProvider,
)
from app.data_providers.twelve_data import TwelveDataProvider
from app.data_providers.yahoo import YahooFinanceProvider
from app.core.config import get_settings


_PROVIDERS: dict[str, type[BaseDataProvider]] = {
    YahooFinanceProvider.name: YahooFinanceProvider,
    FinancialModelingPrepProvider.name: FinancialModelingPrepProvider,
    TwelveDataProvider.name: TwelveDataProvider,
    AlphaVantageProvider.name: AlphaVantageProvider,
    FinnhubProvider.name: FinnhubProvider,
    ExchangeRateProvider.name: ExchangeRateProvider,
    SecEdgarProvider.name: SecEdgarProvider,
}

_API_KEY_SETTINGS: dict[str, str | None] = {
    YahooFinanceProvider.name: None,
    FinancialModelingPrepProvider.name: "fmp_api_key",
    TwelveDataProvider.name: "twelve_data_api_key",
    AlphaVantageProvider.name: "alpha_vantage_api_key",
    FinnhubProvider.name: "finnhub_api_key",
    ExchangeRateProvider.name: "exchange_rate_api_key",
    SecEdgarProvider.name: None,
}


def list_providers() -> list[str]:
    return sorted(_PROVIDERS)


def provider_enabled(name: str) -> bool:
    if name not in _PROVIDERS:
        return False
    setting_name = _API_KEY_SETTINGS.get(name)
    if setting_name is None:
        return True
    value = getattr(get_settings(), setting_name, None)
    return bool(value and str(value).strip())


def get_provider(name: str, *, allow_fallback: bool = True, use_cache: bool = True) -> BaseDataProvider:
    provider_class = _PROVIDERS.get(name)
    if provider_class is None:
        raise DataProviderError(f"Unknown data provider: {name}")
    if not provider_enabled(name) or not getattr(provider_class, "implemented", True):
        if allow_fallback:
            provider_class = YahooFinanceProvider
        else:
            raise DataProviderError(f"{name} provider is disabled because its API key is missing.")
    provider = provider_class()
    return CachedDataProvider(provider) if use_cache else provider
