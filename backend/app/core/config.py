from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import os


BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = BACKEND_ROOT / "data" / "truetrader.db"

try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_ROOT.parent / ".env")
    load_dotenv(BACKEND_ROOT / ".env", override=False)
except ImportError:
    pass


def _default_database_url() -> str:
    default_path = Path("/tmp/truetrader.db") if os.getenv("VERCEL") else DEFAULT_DB_PATH
    db_path = Path(os.getenv("TRUETRADER_DB_PATH", default_path))
    return f"sqlite:///{db_path.as_posix()}"


def _csv_env(name: str, default: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in os.getenv(name, default).split(",") if item.strip())


def _default_api_prefix() -> str:
    return "" if os.getenv("VERCEL") else "/api"


@dataclass(frozen=True)
class Settings:
    app_name: str = "TrueTrader"
    api_prefix: str = os.getenv("API_PREFIX", _default_api_prefix())
    database_url: str = os.getenv("DATABASE_URL", _default_database_url())
    default_data_provider: str = os.getenv("DEFAULT_DATA_PROVIDER", "yahoo")
    default_ai_provider: str = os.getenv("DEFAULT_AI_PROVIDER", "local")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    fmp_api_key: str | None = os.getenv("FMP_API_KEY")
    twelve_data_api_key: str | None = os.getenv("TWELVE_DATA_API_KEY")
    alpha_vantage_api_key: str | None = os.getenv("ALPHA_VANTAGE_API_KEY")
    finnhub_api_key: str | None = os.getenv("FINNHUB_API_KEY")
    exchange_rate_api_key: str | None = os.getenv("EXCHANGE_RATE_API_KEY")
    provider_cache_ttl_seconds: int = int(os.getenv("PROVIDER_CACHE_TTL_SECONDS", "900"))
    provider_retry_attempts: int = int(os.getenv("PROVIDER_RETRY_ATTEMPTS", "3"))
    provider_retry_backoff_seconds: float = float(os.getenv("PROVIDER_RETRY_BACKOFF_SECONDS", "1.0"))
    provider_min_interval_seconds: float = float(os.getenv("PROVIDER_MIN_INTERVAL_SECONDS", "0.35"))
    provider_timeout_seconds: float = float(os.getenv("PROVIDER_TIMEOUT_SECONDS", "15"))
    default_history_period: str = os.getenv("DEFAULT_HISTORY_PERIOD", "2y")
    cors_origins: tuple[str, ...] = _csv_env(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
