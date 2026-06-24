from datetime import date, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Candle, Symbol
from app.services.journal import ResearchJournalService
from app.services.opportunities import OpportunityRankingService
from app.services.validation import StrategyValidationService, ValidationConfig


def make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return SessionLocal()


def add_long_history_symbol(db):
    symbol = Symbol(ticker="LONG", market="US", asset_type="stock", provider_symbol="LONG", currency="USD", name="Long History")
    db.add(symbol)
    db.flush()
    start = date(2018, 1, 1)
    for index in range(2550):
        close = 80 + index * 0.035
        if index % 120 == 0 and index > 220:
            close += 7
        volume = 1_000_000 + index * 10
        if index % 120 == 0 and index > 220:
            volume = 2_200_000
        db.add(
            Candle(
                symbol_id=symbol.id,
                timeframe="daily",
                date=start + timedelta(days=index),
                open=close - 0.4,
                high=close + 1.2,
                low=close - 1.2,
                close=close,
                adjusted_close=close,
                volume=volume,
                provider="test",
            )
        )
    db.commit()
    return symbol


def test_walk_forward_validation_returns_research_only_contract():
    db = make_session()
    add_long_history_symbol(db)

    result = StrategyValidationService(db).validate(
        ValidationConfig(
            strategy_name="Swing Breakout Watchlist",
            market="US",
            symbol_universe=["LONG"],
            rolling_windows=3,
        )
    )

    assert result["walk_forward_results"]
    assert result["robustness_score"] >= 0
    assert result["strategy_status"] in {
        "failed validation",
        "needs more testing",
        "watchlist use only",
        "research-approved",
        "strong historical performance but not guaranteed",
    }
    assert result["parameter_sensitivity"]
    assert "guarantee" in result["overfitting_warnings"][0].lower()
    db.close()


def test_opportunity_ranking_is_explainable_and_risk_gated():
    db = make_session()
    add_long_history_symbol(db)

    response = OpportunityRankingService(db).rankings(market="US")

    assert response["rankings"]
    row = response["rankings"][0]
    assert "final_opportunity_score" in row
    assert "score_breakdown" in row
    assert row["ranking_category"] in {
        "elite watchlist",
        "strong watchlist",
        "good but risky",
        "wait for confirmation",
        "weak setup",
        "avoid",
    }
    assert "research-only" in row["explanation"]
    db.close()


def test_research_journal_create_review_and_export_csv():
    db = make_session()
    add_long_history_symbol(db)
    service = ResearchJournalService(db)

    entry = service.create(
        {
            "entry_date": date.today(),
            "symbol": "LONG",
            "market": "US",
            "idea_type": "watchlist",
            "strategy": "Trend Pullback Watchlist",
            "setup_score": 62,
            "risk_score": 44,
            "technical_summary": "Constructive trend, manual review only.",
            "fundamental_summary": "Valuation needs checking.",
            "reason_for_adding": "Testing journal workflow.",
            "tags": ["review"],
        }
    )
    review = service.review("weekly")
    csv_text = service.export_csv()

    assert entry["symbol"] == "LONG"
    assert review["entry_count"] == 1
    assert review["coach_observations"]
    assert "LONG" in csv_text
    db.close()
