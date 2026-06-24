from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any, Callable, TypeVar

from app.core.config import BACKEND_ROOT, get_settings
from app.data_providers.base import CandleData, FundamentalsData, LatestPriceData, MetadataData

T = TypeVar("T")

CACHE_PATH = BACKEND_ROOT / "data" / "provider_cache.json"


class ProviderResponseCache:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = CACHE_PATH

    def get_or_set(self, key: str, loader: Callable[[], T], serializer: Callable[[T], Any], deserializer: Callable[[Any], T]) -> T:
        if self.settings.provider_cache_ttl_seconds <= 0:
            return loader()
        now = datetime.now(timezone.utc)
        cache = self._read()
        item = cache.get(key)
        if item:
            try:
                expires_at = datetime.fromisoformat(item["expires_at"])
            except (KeyError, ValueError, TypeError):
                expires_at = now - timedelta(seconds=1)
            if expires_at > now:
                return deserializer(item.get("payload"))
        value = loader()
        cache[key] = {
            "expires_at": (now + timedelta(seconds=self.settings.provider_cache_ttl_seconds)).isoformat(),
            "payload": serializer(value),
        }
        self._write(cache)
        return value

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, cache: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(cache, default=str, separators=(",", ":")), encoding="utf-8")


def _date(value: str | date) -> date:
    return value if isinstance(value, date) else date.fromisoformat(value)


def _datetime(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def serialize_candles(value: list[CandleData]) -> list[dict[str, Any]]:
    return [asdict(item) for item in value]


def deserialize_candles(value: Any) -> list[CandleData]:
    return [CandleData(**{**item, "date": _date(item["date"])}) for item in value or []]


def serialize_latest(value: LatestPriceData) -> dict[str, Any]:
    return asdict(value)


def deserialize_latest(value: Any) -> LatestPriceData:
    return LatestPriceData(**{**(value or {}), "as_of": _datetime((value or {}).get("as_of"))})


def serialize_metadata(value: MetadataData) -> dict[str, Any]:
    return asdict(value)


def deserialize_metadata(value: Any) -> MetadataData:
    return MetadataData(**(value or {}))


def serialize_fundamentals(value: FundamentalsData) -> dict[str, Any]:
    return asdict(value)


def deserialize_fundamentals(value: Any) -> FundamentalsData:
    return FundamentalsData(**(value or {}))
