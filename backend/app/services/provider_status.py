from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data_providers.registry import provider_enabled
from app.db.models import Candle, LatestPrice


PROVIDER_CONFIG = [
    {
        "name": "yahoo",
        "label": "Yahoo Finance / yfinance",
        "env_key": None,
        "default_enabled": True,
        "notes": "Default free provider. Can be delayed, incomplete, or rate-limited.",
    },
    {
        "name": "financial_modeling_prep",
        "label": "Financial Modeling Prep",
        "env_key": "FMP_API_KEY",
        "default_enabled": False,
        "implemented": True,
        "notes": "Implemented for quotes, EOD candles, company profile, and basic fundamentals. Cached to reduce API usage.",
    },
    {
        "name": "twelve_data",
        "label": "Twelve Data",
        "env_key": "TWELVE_DATA_API_KEY",
        "default_enabled": False,
        "implemented": True,
        "notes": "Implemented for quotes, daily/weekly/monthly candles, and profile metadata. Fundamentals may be unavailable on free tiers.",
    },
    {
        "name": "alpha_vantage",
        "label": "Alpha Vantage",
        "env_key": "ALPHA_VANTAGE_API_KEY",
        "default_enabled": False,
        "implemented": False,
        "notes": "Placeholder until API integration is implemented.",
    },
    {
        "name": "finnhub",
        "label": "Finnhub",
        "env_key": "FINNHUB_API_KEY",
        "default_enabled": False,
        "implemented": True,
        "notes": "Implemented for quotes, company profile, and basic company metrics. Candle history uses yfinance, FMP, or Twelve Data fallback in this build.",
    },
    {
        "name": "exchange_rate",
        "label": "ExchangeRate-API",
        "env_key": "EXCHANGE_RATE_API_KEY",
        "default_enabled": False,
        "implemented": False,
        "notes": "Reserved for future currency conversion context only. No trading API.",
    },
    {
        "name": "sec_edgar",
        "label": "SEC EDGAR",
        "env_key": None,
        "default_enabled": True,
        "implemented": False,
        "notes": "Free keyless US filings/fundamentals provider placeholder. Data unavailable until integration is implemented.",
    },
    {
        "name": "openai",
        "label": "OpenAI explanations",
        "env_key": "OPENAI_API_KEY",
        "default_enabled": False,
        "implemented": False,
        "notes": "Optional AI explanation provider. Disabled by default; local rule-based AI remains default.",
    },
]


class ProviderStatusService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def statuses(self) -> list[dict]:
        rows = []
        for provider in PROVIDER_CONFIG:
            key_detected = self._key_detected(provider["env_key"])
            enabled = provider["default_enabled"] if provider["name"] == "sec_edgar" else provider["default_enabled"] or key_detected
            if provider["name"] not in {"openai", "sec_edgar"}:
                enabled = provider_enabled(provider["name"])
            error_status = None
            if provider["env_key"] and not key_detected:
                error_status = "API key missing; provider disabled gracefully."
            elif not provider.get("implemented", provider["name"] == "yahoo"):
                error_status = "Provider is a safe placeholder; missing data is reported as data unavailable."
            rows.append(
                {
                    "name": provider["name"],
                    "label": provider["label"],
                    "enabled": enabled,
                    "api_key_required": provider["env_key"] is not None,
                    "api_key_detected": key_detected,
                    "last_successful_fetch": self._last_successful_fetch(provider["name"]),
                    "error_status": error_status,
                    "notes": provider["notes"],
                    "default_provider": provider["name"] == self.settings.default_data_provider,
                    "broker_api": False,
                    "trading_api": False,
                }
            )
        return rows

    def _key_detected(self, env_key: str | None) -> bool:
        if not env_key:
            return False
        setting_name = env_key.lower()
        value = getattr(self.settings, setting_name, None)
        return bool(value and str(value).strip())

    def _last_successful_fetch(self, provider_name: str) -> datetime | None:
        latest_price = self.db.scalar(select(func.max(LatestPrice.updated_at)).where(LatestPrice.provider == provider_name))
        latest_candle = self.db.scalar(select(func.max(Candle.updated_at)).where(Candle.provider == provider_name))
        values = [value for value in (latest_price, latest_candle) if value is not None]
        return max(values) if values else None
