from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

IdeaType = Literal["investing", "swing", "avoid", "watchlist"]
JournalIdeaType = Literal["investing", "swing", "avoid", "watchlist", "rejected"]
Market = Literal["IN", "US"]
AssetType = Literal["stock", "etf", "index"]
Timeframe = Literal["daily", "weekly", "monthly"]
AITask = Literal[
    "technical_setup",
    "fundamental_score",
    "watchlist_reason",
    "stock_rejected",
    "risk_reward",
    "backtest_result",
    "walk_forward_validation",
    "overfitting_warning",
    "no_clear_setup",
    "weekly_research_mistakes",
]


class SymbolCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    market: Market
    asset_type: AssetType = "stock"
    provider_symbol: str | None = None
    name: str | None = None
    exchange: str | None = None
    currency: str | None = None


class SymbolRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    market: str
    asset_type: str
    provider_symbol: str
    name: str | None = None
    exchange: str | None = None
    currency: str | None = None
    sector: str | None = None
    industry: str | None = None
    updated_at: datetime


class CandleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    timeframe: str
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None
    adjusted_close: float | None = None
    volume: int | None = None
    provider: str
    is_adjusted: bool = False


class LatestPriceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    price: float | None = None
    previous_close: float | None = None
    price_change: float | None = None
    change_percent: float | None = None
    currency: str | None = None
    as_of: datetime | None = None
    provider: str
    updated_at: datetime


class WatchlistItemCreate(BaseModel):
    symbol_id: int
    notes: str | None = None


class WatchlistCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = None


class WatchlistItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    notes: str | None = None
    added_at: datetime
    symbol: SymbolRead


class WatchlistRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    items: list[WatchlistItemRead] = []
    updated_at: datetime


class RefreshResult(BaseModel):
    symbol_id: int
    symbol: str
    provider_symbol: str
    refreshed_timeframes: list[str]
    candles_upserted: int
    latest_price_updated: bool
    fundamentals_updated: bool
    warnings: list[str] = []


class MarketMover(BaseModel):
    symbol: str
    market: str
    price: float | None
    change_percent: float | None


class MarketOverview(BaseModel):
    symbol_count: int
    watchlist_count: int
    latest_price_count: int
    last_updated: datetime | None
    top_gainers: list[MarketMover]
    top_decliners: list[MarketMover]
    provider: str
    restrictions: list[str]


class IdeaRead(BaseModel):
    symbol: str
    market: str
    idea_type: IdeaType
    setup_score: float
    risk_score: float
    entry_zone: str
    stop_loss_zone: str
    target_zone: str
    risk_reward: float | None
    bullish_reasons: list[str]
    bearish_risks: list[str]
    invalidation_condition: str
    data_quality_warning: str | None
    not_financial_advice_disclaimer: str


class ModuleStatus(BaseModel):
    key: str
    label: str
    status: str
    description: str


class AIExplanationRequest(BaseModel):
    task: AITask
    context: dict[str, Any] = Field(default_factory=dict)
    provider: str | None = None


class AIExplanationRead(BaseModel):
    task: str
    title: str
    provider: str
    summary: str
    bullish_case: list[str]
    bearish_case: list[str]
    risks: list[str]
    invalidation_condition: str
    missing_data_note: str
    coach_actions: list[str]
    safety_rules: list[str]
    openai_configured: bool | None = None


class ReportFiltersRead(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    market: str | None = None
    strategy: str | None = None
    symbol: str | None = None
    idea_type: str | None = None


class ReportRead(BaseModel):
    generated_at: datetime
    filters: ReportFiltersRead
    summary: dict[str, Any]
    reports: dict[str, Any]
    metrics: dict[str, Any]
    reality_check: list[dict[str, Any]]
    warnings: list[str]


class ProviderStatusRead(BaseModel):
    name: str
    label: str
    enabled: bool
    api_key_required: bool
    api_key_detected: bool
    last_successful_fetch: datetime | None
    error_status: str | None
    notes: str
    default_provider: bool
    broker_api: bool
    trading_api: bool


class StrategyReadinessRead(BaseModel):
    strategy_name: str
    market: str | None
    readiness_level: str
    generated_at: datetime
    checklist: list[dict[str, Any]]
    evidence_summary: dict[str, Any]
    failure_reasons: list[str]
    warning_reasons: list[str]
    next_improvement_suggestions: list[str]
    warning_banner: str
    allowed_readiness_levels: list[str]


class TechnicalAnalysisRead(BaseModel):
    symbol: str
    name: str | None = None
    market: str
    asset_type: str
    latest_close: float | None = None
    data_points: int
    data_updated_time: datetime | None = None
    trend: str
    moving_average_structure: str
    momentum_score: float
    volume_score: float
    volatility_score: float
    trend_strength_score: float
    technical_score: float
    risk_score: float
    risk_level: str
    support_levels: list[float]
    resistance_levels: list[float]
    breakout_status: str
    pullback_status: str
    warning_badges: list[str]
    explanation: str
    indicators: dict[str, Any]
    flags: dict[str, Any]


class FundamentalAnalysisRead(BaseModel):
    symbol: str
    name: str | None = None
    market: str
    growth: dict[str, Any]
    profitability: dict[str, Any]
    balance_sheet: dict[str, Any]
    valuation: dict[str, Any]
    quality: dict[str, Any]
    market_strength: dict[str, Any]
    scores: dict[str, Any]
    classification: str
    red_flags: list[str]
    valuation_warnings: list[str]
    missing_data: list[str]
    explanation: str


class StrategyIdeaRead(BaseModel):
    symbol: str
    market: str
    strategy_name: str
    timeframe: str
    entry_zone: str
    stop_loss_zone: str
    target_1: str
    target_2: str
    risk_reward: float | None
    setup_score: float
    confidence_score: float
    bullish_reasons: list[str]
    bearish_risks: list[str]
    invalidation_condition: str
    risk_label: str
    final_category: str
    trend: str
    volume_label: str
    risk_review: dict[str, Any] | None = None
    not_financial_advice_disclaimer: str


class RiskReviewRead(BaseModel):
    symbol: str | None = None
    market: str | None = None
    approved_for_watchlist: bool
    rejected_for_watchlist: bool
    rejection_reasons: list[str]
    warnings: list[str]
    risk_score: float
    volatility_risk: float
    liquidity_risk: float
    trend_risk: float
    event_risk: float
    data_quality_risk: float
    risk_reward: float | None
    invalidation_condition: str
    final_risk_label: str
    explanation: str


class RiskDashboardRead(BaseModel):
    settings: dict[str, Any]
    summary: dict[str, Any]
    reviews: list[RiskReviewRead]


class BacktestRequest(BaseModel):
    strategy_name: str = "Swing Breakout Watchlist"
    initial_capital: float = Field(default=100_000, gt=0)
    fixed_position_size: float = Field(default=10_000, gt=0)
    risk_per_trade_pct: float = Field(default=1.0, gt=0, le=10)
    brokerage_estimate: float = Field(default=20.0, ge=0)
    slippage_bps: float = Field(default=5.0, ge=0)
    fees_taxes_bps: float = Field(default=0.0, ge=0)
    start_date: date | None = None
    end_date: date | None = None
    market: str | None = None
    symbol_universe: list[str] = []
    benchmark_symbol: str | None = None
    long_only: bool = True
    no_leverage: bool = True
    max_holding_days: int = Field(default=20, ge=1, le=252)


class BacktestTradeRead(BaseModel):
    symbol: str
    market: str
    entry_date: date
    exit_date: date
    entry_price: float
    exit_price: float
    quantity: float
    gross_pnl: float
    net_pnl: float
    return_pct: float
    holding_period_days: int
    exit_reason: str
    costs: float


class BacktestRunRead(BaseModel):
    id: int
    name: str
    strategy_name: str
    market: str | None
    start_date: date | None
    end_date: date | None
    parameters: dict[str, Any]
    results: dict[str, Any]
    warnings: list[str]
    status: str
    created_at: datetime
    trades: list[BacktestTradeRead]


class BacktestRunSummaryRead(BaseModel):
    id: int
    name: str
    strategy_name: str
    market: str | None
    created_at: datetime
    status: str
    results: dict[str, Any]
    warnings: list[str]


class WalkForwardWindowRequest(BaseModel):
    train_start: date
    train_end: date
    test_start: date
    test_end: date


class ValidationRequest(BacktestRequest):
    train_years: int = Field(default=4, ge=1, le=10)
    test_years: int = Field(default=1, ge=1, le=3)
    rolling_windows: int = Field(default=3, ge=1, le=6)
    windows: list[WalkForwardWindowRequest] = Field(default_factory=list)


class ValidationRunRead(BaseModel):
    id: int
    strategy_name: str
    market: str | None
    walk_forward_results: list[dict[str, Any]]
    regime_performance: list[dict[str, Any]]
    parameter_sensitivity: list[dict[str, Any]]
    sensitivity_summary: dict[str, Any]
    robustness_score: float
    strategy_status: str
    overfitting_warnings: list[str]
    not_financial_advice_disclaimer: str
    created_at: datetime


class ValidationRunSummaryRead(BaseModel):
    id: int
    strategy_name: str
    market: str | None
    robustness_score: float
    strategy_status: str
    overfitting_warnings: list[str]
    created_at: datetime


class OpportunityRankingRead(BaseModel):
    symbol: str
    name: str | None = None
    market: str
    asset_type: str
    latest_price: float | None = None
    trend: str
    technical_score: float
    fundamental_score: float
    risk_score: float
    strategy_score: float
    validation_score: float
    final_opportunity_score: float
    ranking_category: str
    approved_for_watchlist: bool
    strategy_name: str
    risk_label: str
    score_breakdown: dict[str, Any]
    high_reasons: list[str]
    low_reasons: list[str]
    explanation: str
    not_financial_advice_disclaimer: str


class OpportunityRankingResponse(BaseModel):
    rankings: list[OpportunityRankingRead]
    top_10_ideas: list[OpportunityRankingRead]
    rejected_ideas: list[dict[str, Any]]
    validation_context: dict[str, Any]


class JournalEntryCreate(BaseModel):
    entry_date: date = Field(default_factory=date.today)
    symbol: str = Field(..., min_length=1, max_length=32)
    market: Market
    idea_type: JournalIdeaType
    strategy: str | None = None
    setup_score: float | None = Field(default=None, ge=0, le=100)
    risk_score: float | None = Field(default=None, ge=0, le=100)
    technical_summary: str | None = None
    fundamental_summary: str | None = None
    reason_for_adding: str | None = None
    reason_for_rejecting: str | None = None
    entry_zone_considered: str | None = None
    stop_loss_zone_considered: str | None = None
    target_zone_considered: str | None = None
    future_review_notes: str | None = None
    mistake_category: str | None = None
    emotion_category: str | None = None
    user_notes: str | None = None
    tags: list[str] = Field(default_factory=list)
    screenshot_path: str | None = None


class JournalEntryRead(BaseModel):
    id: int
    date: date
    symbol: str
    market: str
    idea_type: str
    strategy: str | None = None
    setup_score: float | None = None
    risk_score: float | None = None
    technical_summary: str | None = None
    fundamental_summary: str | None = None
    reason_for_adding: str | None = None
    reason_for_rejecting: str | None = None
    entry_zone_considered: str | None = None
    stop_loss_zone_considered: str | None = None
    target_zone_considered: str | None = None
    future_review_notes: str | None = None
    mistake_category: str | None = None
    emotion_category: str | None = None
    user_notes: str | None = None
    tags: list[str]
    screenshot_path: str | None = None
    created_at: datetime
    updated_at: datetime


class JournalReviewRead(BaseModel):
    period: str
    entry_count: int
    coach_observations: list[str]
    mistake_breakdown: dict[str, Any]
    emotion_breakdown: dict[str, Any]
    strategy_review: list[dict[str, Any]]
    later_price_movement: list[dict[str, Any]]


class DashboardOverviewRead(BaseModel):
    indian_market_overview: dict[str, Any]
    us_market_overview: dict[str, Any]
    watchlist_summary: dict[str, Any]
    top_trending_watchlist_stocks: list[dict[str, Any]]
    weak_watchlist_stocks: list[dict[str, Any]]
    high_volume_movers: list[dict[str, Any]]
    stocks_near_52_week_high: list[dict[str, Any]]
    stocks_near_support: list[dict[str, Any]]
    stocks_near_resistance: list[dict[str, Any]]
    risk_warning_cards: list[dict[str, Any]]
    data_freshness_status: dict[str, Any]
    watchlist_rows: list[dict[str, Any]]
