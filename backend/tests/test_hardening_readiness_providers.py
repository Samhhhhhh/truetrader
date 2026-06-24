from datetime import date, timedelta
import json

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import BacktestRun, BacktestTrade, Candle, FundamentalSnapshot, Symbol, ValidationRun
from app.data_providers.base import DataProviderError
from app.data_providers.finnhub import FinnhubProvider
from app.data_providers.fmp import FinancialModelingPrepProvider
from app.data_providers.registry import get_provider, list_providers
from app.data_providers.twelve_data import TwelveDataProvider
from app.services.fundamentals import FundamentalAnalyzer
from app.services.provider_status import ProviderStatusService
from app.services.reports import ReportService
from app.services.strategy_readiness import StrategyReadinessService


def make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return SessionLocal()


def add_history(db, ticker="READY", market="US"):
    symbol = Symbol(ticker=ticker, market=market, asset_type="stock", provider_symbol=ticker, currency="USD")
    db.add(symbol)
    db.flush()
    start = date(2020, 1, 1)
    for index in range(520):
        close = 100 + index * 0.12
        db.add(
            Candle(
                symbol_id=symbol.id,
                timeframe="daily",
                date=start + timedelta(days=index),
                open=close - 0.4,
                high=close + 1.0,
                low=close - 1.0,
                close=close,
                adjusted_close=close,
                volume=1_000_000 + index,
                provider="yahoo",
            )
        )
    db.commit()
    return symbol


def add_backtest_and_validation(db, strategy="Trend Pullback Watchlist", market="US"):
    run = BacktestRun(
        strategy_name=strategy,
        market=market,
        results_json=json.dumps(
            {
                "total_return": 18.5,
                "return_after_costs": 18500,
                "return_before_costs": 20000,
                "max_drawdown": 12.2,
                "number_of_trades": 35,
                "profit_factor": 1.6,
                "expectancy": 528,
            }
        ),
        warnings_json=json.dumps([]),
    )
    db.add(run)
    db.flush()
    for index in range(35):
        db.add(
            BacktestTrade(
                run_id=run.id,
                symbol="READY" if index % 2 == 0 else "READY2",
                market=market,
                entry_date=date(2024, 1, 1) + timedelta(days=index * 3),
                exit_date=date(2024, 1, 2) + timedelta(days=index * 3),
                entry_price=100,
                exit_price=102,
                quantity=10,
                gross_pnl=20,
                net_pnl=15,
                return_pct=1.5,
                holding_period_days=1,
                exit_reason="target",
                costs=5,
            )
        )
    validation = ValidationRun(
        strategy_name=strategy,
        market=market,
        robustness_score=68,
        status="research-approved",
        results_json=json.dumps(
            {
                "walk_forward_results": [{}, {}, {}],
                "sensitivity_summary": {"unstable": False, "message": "Parameter sensitivity is acceptable."},
            }
        ),
        warnings_json=json.dumps([]),
    )
    db.add(validation)
    db.commit()


def test_provider_status_never_exposes_keys_and_keeps_yfinance_default():
    db = make_session()
    statuses = ProviderStatusService(db).statuses()
    yahoo = next(row for row in statuses if row["name"] == "yahoo")
    assert yahoo["enabled"] is True
    assert yahoo["api_key_required"] is False
    assert yahoo["default_provider"] is True
    assert all("api_key_detected" in row and "api_key_required" in row for row in statuses)
    assert all("api_key_value" not in row and "secret" not in row for row in statuses)
    assert all(row["broker_api"] is False and row["trading_api"] is False for row in statuses)
    db.close()


def test_optional_provider_registry_falls_back_to_yfinance_for_unimplemented_sources():
    providers = list_providers()
    assert "finnhub" in providers
    assert "sec_edgar" in providers
    assert "exchange_rate" in providers
    assert get_provider("financial_modeling_prep").name in {"financial_modeling_prep", "yahoo"}
    assert get_provider("twelve_data").name in {"twelve_data", "yahoo"}
    assert get_provider("finnhub").name in {"finnhub", "yahoo"}
    assert get_provider("sec_edgar").name == "yahoo"


def test_fmp_provider_parses_quote_profile_fundamentals_and_candles_without_network():
    class FakeFmp(FinancialModelingPrepProvider):
        def __init__(self):
            pass

        def _request(self, endpoint, params):
            if endpoint == "quote":
                return [{"price": 110, "previousClose": 100, "change": 10, "changesPercentage": 10, "pe": 24}]
            if endpoint == "profile":
                return [{"companyName": "Example Inc", "exchangeShortName": "NASDAQ", "currency": "USD", "sector": "Tech", "industry": "Software", "mktCap": 1000, "beta": 1.1}]
            if endpoint == "income-statement":
                return [{"revenue": 120, "netIncome": 20, "eps": 2, "operatingIncome": 30}, {"revenue": 100, "netIncome": 10, "eps": 1}]
            if endpoint == "historical-price-eod/full":
                return [
                    {"date": "2026-01-02", "open": 101, "high": 112, "low": 100, "close": 110, "adjClose": 110, "volume": 1200},
                    {"date": "2026-01-01", "open": 100, "high": 108, "low": 99, "close": 105, "adjClose": 105, "volume": 1000},
                ]
            return []

    provider = FakeFmp()
    query = type("Query", (), {"provider_symbol": "AAPL", "market": "US", "asset_type": "stock"})()
    candles = provider.get_candles(query, "daily", period="1y")
    quote = provider.get_latest_price(query)
    metadata = provider.get_metadata(query)
    fundamentals = provider.get_fundamentals(query)

    assert candles[0].date.isoformat() == "2026-01-01"
    assert quote.price == 110
    assert metadata.name == "Example Inc"
    assert fundamentals.market_cap == 1000
    assert fundamentals.raw["revenueGrowth"] == 0.2


def test_twelve_data_provider_parses_quote_profile_and_candles_without_network():
    class FakeTwelveData(TwelveDataProvider):
        def __init__(self):
            pass

        def _request(self, endpoint, params):
            if endpoint == "time_series":
                return {
                    "values": [
                        {"datetime": "2026-01-01", "open": "100", "high": "110", "low": "99", "close": "108", "volume": "1000"},
                        {"datetime": "2026-01-02", "open": "108", "high": "112", "low": "104", "close": "111", "volume": "1200"},
                    ]
                }
            if endpoint == "quote":
                return {"close": "111", "previous_close": "108", "change": "3", "percent_change": "2.7778", "currency": "USD"}
            if endpoint == "profile":
                return {"name": "Example Inc", "exchange": "NASDAQ", "currency": "USD", "sector": "Technology", "industry": "Software"}
            return {}

    provider = FakeTwelveData()
    query = type("Query", (), {"provider_symbol": "AAPL", "market": "US", "asset_type": "stock"})()
    candles = provider.get_candles(query, "daily", period="1y")
    quote = provider.get_latest_price(query)
    metadata = provider.get_metadata(query)
    fundamentals = provider.get_fundamentals(query)

    assert len(candles) == 2
    assert candles[-1].close == 111
    assert quote.price == 111
    assert metadata.sector == "Technology"
    assert fundamentals.raw["warning"] == "Twelve Data fundamentals unavailable on this tier."


def test_finnhub_provider_parses_quote_profile_and_metrics_without_network():
    class FakeFinnhub(FinnhubProvider):
        def __init__(self):
            pass

        def _request(self, endpoint, params):
            if endpoint == "quote":
                return {"c": 225, "pc": 220}
            if endpoint == "stock/profile2":
                return {
                    "name": "Example Inc",
                    "ticker": "AAPL",
                    "exchange": "NASDAQ",
                    "currency": "USD",
                    "finnhubIndustry": "Technology",
                    "marketCapitalization": 3500000,
                }
            if endpoint == "stock/metric":
                return {"metric": {"peNormalizedAnnual": 30, "pbAnnual": 12, "dividendYieldIndicatedAnnual": 0.5, "beta": 1.2}}
            return {}

    provider = FakeFinnhub()
    query = type("Query", (), {"provider_symbol": "AAPL", "market": "US", "asset_type": "stock"})()
    quote = provider.get_latest_price(query)
    metadata = provider.get_metadata(query)
    fundamentals = provider.get_fundamentals(query)

    assert quote.price == 225
    assert round(quote.change_percent, 2) == 2.27
    assert metadata.industry == "Technology"
    assert fundamentals.market_cap == 3500000
    assert fundamentals.trailing_pe == 30

    try:
        provider.get_candles(query, "daily")
    except DataProviderError as exc:
        assert "Use yfinance, FMP, or Twelve Data" in str(exc)
    else:
        raise AssertionError("Finnhub candles should report data unavailable in the lowest-cost build.")


def test_fundamental_scoring_uses_available_snapshot_and_flags_missing_data():
    db = make_session()
    symbol = add_history(db)
    db.add(
        FundamentalSnapshot(
            symbol_id=symbol.id,
            provider="test",
            trailing_pe=22,
            forward_pe=18,
            price_to_book=4,
            raw_json=json.dumps(
                {
                    "revenueGrowth": 0.18,
                    "earningsGrowth": 0.14,
                    "returnOnEquity": 0.22,
                    "profitMargins": 0.18,
                    "operatingMargins": 0.24,
                    "debtToEquity": 35,
                    "trailingPE": 22,
                    "forwardPE": 18,
                    "priceToBook": 4,
                }
            ),
        )
    )
    db.commit()

    result = FundamentalAnalyzer(db).analyze("READY", "US")
    assert result["scores"]["final_investing_score"] > 0
    assert "missing_data" in result
    assert result["classification"] in {"strong long-term watchlist", "watchlist only", "good but expensive", "high risk", "avoid for now"}
    db.close()


def test_report_generation_contains_reality_check_and_metrics():
    db = make_session()
    add_history(db)
    report = ReportService(db).build(market="US")
    assert "number_of_ideas_generated" in report["metrics"]
    assert report["reality_check"]
    assert report["summary"]["no_live_trading"] is True
    db.close()


def test_strategy_readiness_requires_evidence_and_returns_research_only_banner():
    db = make_session()
    add_history(db)
    add_history(db, ticker="READY2")
    add_backtest_and_validation(db)

    result = StrategyReadinessService(db).check("Trend Pullback Watchlist", "US")
    assert result["readiness_level"] in result["allowed_readiness_levels"]
    assert result["checklist"]
    assert "Never live trading" in result["warning_banner"]
    assert "guaranteed profit" in result["warning_banner"]
    db.close()
