from datetime import date, datetime, timedelta, timezone

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.data_providers.base import (
    BaseDataProvider,
    CandleData,
    FundamentalsData,
    LatestPriceData,
    MetadataData,
    ProviderCapabilities,
    SymbolQuery,
)
from app.db.base import Base
from app.db.models import Candle
from app.schemas import SymbolCreate
from app.services.ideas import IdeaService
from app.services.market_data import MarketDataService
from app.services.strategy_scanner import StrategyScanner
from app.services.technical import TechnicalAnalyzer


class FakeProvider(BaseDataProvider):
    name = "fake"
    capabilities = ProviderCapabilities()

    def get_candles(
        self,
        query: SymbolQuery,
        timeframe: str,
        period: str = "2y",
        adjusted: bool = False,
    ) -> list[CandleData]:
        return [
            CandleData(date=date(2026, 1, 1), open=100, high=110, low=95, close=108, adjusted_close=108, volume=1000),
            CandleData(date=date(2026, 1, 2), open=108, high=112, low=104, close=110, adjusted_close=110, volume=1200),
        ]

    def get_latest_price(self, query: SymbolQuery) -> LatestPriceData:
        return LatestPriceData(
            price=110,
            previous_close=108,
            price_change=2,
            change_percent=1.85,
            currency="USD",
            as_of=datetime.now(timezone.utc),
        )

    def get_metadata(self, query: SymbolQuery) -> MetadataData:
        return MetadataData(name="Example Corp", exchange="NYSE", currency="USD", sector="Technology", raw={})

    def get_fundamentals(self, query: SymbolQuery) -> FundamentalsData:
        return FundamentalsData(market_cap=1_000_000_000, trailing_pe=24.0, raw={"source": "fake"})


def make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return SessionLocal()


def test_refresh_upserts_candles_without_duplicates():
    db = make_session()
    service = MarketDataService(db, provider=FakeProvider())
    symbol = service.add_symbol(SymbolCreate(symbol="AAPL", market="US", asset_type="stock"))

    result = service.refresh_symbol(symbol.id, timeframe="daily")
    assert result.candles_upserted == 2
    assert db.scalar(select(func.count(Candle.id))) == 2

    service.refresh_symbol(symbol.id, timeframe="daily")
    assert db.scalar(select(func.count(Candle.id))) == 2
    db.close()


def test_generated_idea_contains_required_manual_review_fields():
    db = make_session()
    service = MarketDataService(db, provider=FakeProvider())
    symbol = service.add_symbol(SymbolCreate(symbol="AAPL", market="US", asset_type="stock", currency="USD"))

    add_trending_candles(db, symbol.id)
    idea = IdeaService(db).generate_ideas()[0]
    required_fields = {
        "symbol",
        "market",
        "idea_type",
        "setup_score",
        "risk_score",
        "entry_zone",
        "stop_loss_zone",
        "target_zone",
        "risk_reward",
        "bullish_reasons",
        "bearish_risks",
        "invalidation_condition",
        "data_quality_warning",
        "not_financial_advice_disclaimer",
    }
    assert required_fields.issubset(idea)
    assert idea["symbol"] == "AAPL"
    db.close()


def test_technical_analyzer_outputs_professional_fields():
    db = make_session()
    service = MarketDataService(db, provider=FakeProvider())
    symbol = service.add_symbol(SymbolCreate(symbol="AAPL", market="US", asset_type="stock", currency="USD"))
    add_trending_candles(db, symbol.id)

    analysis = TechnicalAnalyzer(db).analyze("AAPL", "US")
    assert analysis["trend"] in {"bullish", "bearish", "sideways"}
    assert "sma20" in analysis["indicators"]
    assert "macd" in analysis["indicators"]
    assert "support_levels" in analysis
    assert "technical_score" in analysis
    db.close()


def test_strategy_scanner_ideas_include_manual_review_contract():
    db = make_session()
    service = MarketDataService(db, provider=FakeProvider())
    symbol = service.add_symbol(SymbolCreate(symbol="AAPL", market="US", asset_type="stock", currency="USD"))
    add_trending_candles(db, symbol.id)

    idea = StrategyScanner(db).scan()[0]
    required_fields = {
        "symbol",
        "market",
        "strategy_name",
        "timeframe",
        "entry_zone",
        "stop_loss_zone",
        "target_1",
        "target_2",
        "risk_reward",
        "setup_score",
        "confidence_score",
        "bullish_reasons",
        "bearish_risks",
        "invalidation_condition",
        "risk_label",
        "final_category",
    }
    assert required_fields.issubset(idea)
    assert idea["final_category"] in {"investing watchlist", "swing watchlist", "high risk", "avoid", "no clear setup"}
    db.close()


def add_trending_candles(db, symbol_id: int) -> None:
    start = date(2025, 1, 1)
    for index in range(220):
        close = 100 + index * 0.4
        db.add(
            Candle(
                symbol_id=symbol_id,
                timeframe="daily",
                date=start + timedelta(days=index),
                open=close - 0.5,
                high=close + 1.0,
                low=close - 1.0,
                close=close,
                adjusted_close=close,
                volume=1_000_000 + index,
                provider="fake",
            )
        )
    db.commit()
