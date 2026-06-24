from datetime import datetime, timezone
import json

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.safety import PROHIBITED_CAPABILITIES
from app.data_providers import get_provider
from app.data_providers.base import BaseDataProvider, DataProviderError, SymbolQuery
from app.db.models import Candle, FundamentalSnapshot, LatestPrice, Symbol, Watchlist
from app.schemas import RefreshResult, SymbolCreate


SUPPORTED_TIMEFRAMES = ("daily", "weekly", "monthly")


def _json_dumps(value: object) -> str:
    return json.dumps(value or {}, default=str, separators=(",", ":"))


def normalize_symbol(
    symbol: str,
    market: str,
    asset_type: str,
    provider_symbol: str | None = None,
) -> tuple[str, str, str, str]:
    raw_symbol = symbol.strip().upper()
    normalized_market = market.strip().upper()
    normalized_asset_type = asset_type.strip().lower()

    if normalized_market not in {"IN", "US"}:
        raise ValueError("Only IN and US markets are supported in the local version.")
    if normalized_asset_type not in {"stock", "etf", "index"}:
        raise ValueError("Asset type must be stock, etf, or index.")

    if provider_symbol:
        normalized_provider_symbol = provider_symbol.strip().upper()
        normalized_symbol = raw_symbol
    elif normalized_market == "IN" and raw_symbol.endswith((".NS", ".BO")):
        normalized_symbol = raw_symbol.rsplit(".", 1)[0]
        normalized_provider_symbol = raw_symbol
    elif normalized_market == "IN" and not raw_symbol.startswith("^"):
        normalized_symbol = raw_symbol
        normalized_provider_symbol = f"{raw_symbol}.NS"
    else:
        normalized_symbol = raw_symbol
        normalized_provider_symbol = raw_symbol

    return normalized_symbol, normalized_market, normalized_asset_type, normalized_provider_symbol


class MarketDataService:
    def __init__(self, db: Session, provider: BaseDataProvider | None = None) -> None:
        self.db = db
        self.settings = get_settings()
        self.provider = provider or get_provider(self.settings.default_data_provider)

    def list_symbols(self) -> list[Symbol]:
        return list(self.db.scalars(select(Symbol).order_by(Symbol.market, Symbol.ticker)))

    def get_symbol(self, symbol_id: int) -> Symbol:
        symbol = self.db.get(Symbol, symbol_id)
        if symbol is None:
            raise ValueError("Symbol not found.")
        return symbol

    def add_symbol(self, payload: SymbolCreate) -> Symbol:
        ticker, market, asset_type, provider_symbol = normalize_symbol(
            payload.symbol,
            payload.market,
            payload.asset_type,
            payload.provider_symbol,
        )
        existing = self.db.scalar(select(Symbol).where(Symbol.ticker == ticker, Symbol.market == market))
        if existing:
            return existing

        symbol = Symbol(
            ticker=ticker,
            market=market,
            asset_type=asset_type,
            provider_symbol=provider_symbol,
            name=payload.name,
            exchange=payload.exchange,
            currency=payload.currency,
        )
        self.db.add(symbol)
        self.db.commit()
        self.db.refresh(symbol)
        return symbol

    def remove_symbol(self, symbol_id: int) -> None:
        symbol = self.get_symbol(symbol_id)
        self.db.delete(symbol)
        self.db.commit()

    def _query_for(self, symbol: Symbol) -> SymbolQuery:
        return SymbolQuery(
            symbol=symbol.ticker,
            market=symbol.market,
            asset_type=symbol.asset_type,
            provider_symbol=symbol.provider_symbol,
        )

    def refresh_symbol(
        self,
        symbol_id: int,
        timeframe: str | None = None,
        period: str | None = None,
        adjusted: bool = False,
    ) -> RefreshResult:
        symbol = self.get_symbol(symbol_id)
        query = self._query_for(symbol)
        selected_timeframes = (timeframe,) if timeframe else SUPPORTED_TIMEFRAMES
        history_period = period or self.settings.default_history_period
        warnings: list[str] = []
        refreshed_timeframes: list[str] = []
        candles_upserted = 0

        for selected_timeframe in selected_timeframes:
            if selected_timeframe not in SUPPORTED_TIMEFRAMES:
                warnings.append(f"Unsupported timeframe skipped: {selected_timeframe}")
                continue
            try:
                candles = self.provider.get_candles(
                    query,
                    timeframe=selected_timeframe,
                    period=history_period,
                    adjusted=adjusted,
                )
            except DataProviderError as exc:
                warnings.append(f"{selected_timeframe}: {exc}")
                continue
            candles_upserted += self._upsert_candles(symbol, selected_timeframe, candles, adjusted)
            refreshed_timeframes.append(selected_timeframe)

        latest_price_updated = self._refresh_latest_price(symbol, query, warnings)
        fundamentals_updated = self._refresh_metadata_and_fundamentals(symbol, query, warnings)
        self.db.commit()

        return RefreshResult(
            symbol_id=symbol.id,
            symbol=symbol.ticker,
            provider_symbol=symbol.provider_symbol,
            refreshed_timeframes=refreshed_timeframes,
            candles_upserted=candles_upserted,
            latest_price_updated=latest_price_updated,
            fundamentals_updated=fundamentals_updated,
            warnings=warnings,
        )

    def _upsert_candles(self, symbol: Symbol, timeframe: str, candles: list, adjusted: bool) -> int:
        upserted = 0
        for candle in candles:
            existing = self.db.scalar(
                select(Candle).where(
                    Candle.symbol_id == symbol.id,
                    Candle.timeframe == timeframe,
                    Candle.date == candle.date,
                )
            )
            if existing:
                target = existing
            else:
                target = Candle(symbol_id=symbol.id, timeframe=timeframe, date=candle.date)
                self.db.add(target)
            target.open = candle.open
            target.high = candle.high
            target.low = candle.low
            target.close = candle.close
            target.adjusted_close = candle.adjusted_close
            target.volume = candle.volume
            target.provider = self.provider.name
            target.is_adjusted = adjusted or candle.is_adjusted
            upserted += 1
        return upserted

    def _refresh_latest_price(self, symbol: Symbol, query: SymbolQuery, warnings: list[str]) -> bool:
        try:
            latest = self.provider.get_latest_price(query)
        except DataProviderError as exc:
            warnings.append(f"latest price: {exc}")
            return False

        row = self.db.scalar(select(LatestPrice).where(LatestPrice.symbol_id == symbol.id))
        if row is None:
            row = LatestPrice(symbol_id=symbol.id)
            self.db.add(row)
        row.price = latest.price
        row.previous_close = latest.previous_close
        row.price_change = latest.price_change
        row.change_percent = latest.change_percent
        row.currency = latest.currency or symbol.currency
        row.as_of = latest.as_of or datetime.now(timezone.utc)
        row.provider = self.provider.name
        return True

    def _refresh_metadata_and_fundamentals(self, symbol: Symbol, query: SymbolQuery, warnings: list[str]) -> bool:
        metadata_updated = False
        try:
            metadata = self.provider.get_metadata(query)
            symbol.name = metadata.name or symbol.name
            symbol.exchange = metadata.exchange or symbol.exchange
            symbol.currency = metadata.currency or symbol.currency
            symbol.sector = metadata.sector or symbol.sector
            symbol.industry = metadata.industry or symbol.industry
            symbol.metadata_json = _json_dumps(metadata.raw)
            metadata_updated = True
        except DataProviderError as exc:
            warnings.append(f"metadata: {exc}")

        fundamentals_updated = False
        try:
            fundamentals = self.provider.get_fundamentals(query)
            if fundamentals.raw or any(
                value is not None
                for value in (
                    fundamentals.market_cap,
                    fundamentals.trailing_pe,
                    fundamentals.forward_pe,
                    fundamentals.price_to_book,
                    fundamentals.dividend_yield,
                    fundamentals.beta,
                )
            ):
                self.db.add(
                    FundamentalSnapshot(
                        symbol_id=symbol.id,
                        provider=self.provider.name,
                        market_cap=fundamentals.market_cap,
                        trailing_pe=fundamentals.trailing_pe,
                        forward_pe=fundamentals.forward_pe,
                        price_to_book=fundamentals.price_to_book,
                        dividend_yield=fundamentals.dividend_yield,
                        beta=fundamentals.beta,
                        raw_json=_json_dumps(fundamentals.raw),
                    )
                )
                fundamentals_updated = True
        except DataProviderError as exc:
            warnings.append(f"fundamentals: {exc}")

        return metadata_updated or fundamentals_updated

    def get_candles(self, symbol_id: int, timeframe: str = "daily", limit: int = 365) -> list[Candle]:
        self.get_symbol(symbol_id)
        statement: Select[tuple[Candle]] = (
            select(Candle)
            .where(Candle.symbol_id == symbol_id, Candle.timeframe == timeframe)
            .order_by(Candle.date.desc())
            .limit(limit)
        )
        return list(reversed(self.db.scalars(statement).all()))

    def get_latest_price(self, symbol_id: int) -> LatestPrice | None:
        self.get_symbol(symbol_id)
        return self.db.scalar(select(LatestPrice).where(LatestPrice.symbol_id == symbol_id))

    def get_market_overview(self) -> dict:
        latest_rows = self.db.execute(select(Symbol, LatestPrice).join(LatestPrice)).all()
        movers = [
            {
                "symbol": symbol.ticker,
                "market": symbol.market,
                "price": latest.price,
                "change_percent": latest.change_percent,
            }
            for symbol, latest in latest_rows
            if latest.change_percent is not None
        ]
        movers.sort(key=lambda item: item["change_percent"], reverse=True)

        return {
            "symbol_count": self.db.scalar(select(func.count(Symbol.id))) or 0,
            "watchlist_count": self.db.scalar(select(func.count(Watchlist.id))) or 0,
            "latest_price_count": self.db.scalar(select(func.count(LatestPrice.id))) or 0,
            "last_updated": self.db.scalar(select(func.max(LatestPrice.updated_at))),
            "top_gainers": movers[:5],
            "top_decliners": list(reversed(movers[-5:])),
            "provider": self.provider.name,
            "restrictions": list(PROHIBITED_CAPABILITIES),
        }
