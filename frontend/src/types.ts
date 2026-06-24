export type Market = "IN" | "US";
export type AssetType = "stock" | "etf" | "index";
export type Timeframe = "daily" | "weekly" | "monthly";

export interface SymbolRead {
  id: number;
  symbol: string;
  market: Market;
  asset_type: AssetType;
  provider_symbol: string;
  name?: string | null;
  exchange?: string | null;
  currency?: string | null;
  sector?: string | null;
  industry?: string | null;
  updated_at: string;
}

export interface CandleRead {
  date: string;
  timeframe: Timeframe;
  open?: number | null;
  high?: number | null;
  low?: number | null;
  close?: number | null;
  adjusted_close?: number | null;
  volume?: number | null;
  provider: string;
  is_adjusted: boolean;
}

export interface LatestPriceRead {
  price?: number | null;
  previous_close?: number | null;
  price_change?: number | null;
  change_percent?: number | null;
  currency?: string | null;
  as_of?: string | null;
  provider: string;
  updated_at: string;
}

export interface WatchlistItemRead {
  id: number;
  notes?: string | null;
  added_at: string;
  symbol: SymbolRead;
}

export interface WatchlistRead {
  id: number;
  name: string;
  description?: string | null;
  items: WatchlistItemRead[];
  updated_at: string;
}

export interface RefreshResult {
  symbol_id: number;
  symbol: string;
  provider_symbol: string;
  refreshed_timeframes: Timeframe[];
  candles_upserted: number;
  latest_price_updated: boolean;
  fundamentals_updated: boolean;
  warnings: string[];
}

export interface MarketMover {
  symbol: string;
  market: Market;
  price?: number | null;
  change_percent?: number | null;
}

export interface MarketOverview {
  symbol_count: number;
  watchlist_count: number;
  latest_price_count: number;
  last_updated?: string | null;
  top_gainers: MarketMover[];
  top_decliners: MarketMover[];
  provider: string;
  restrictions: string[];
}

export interface IdeaRead {
  symbol: string;
  market: Market;
  idea_type: "investing" | "swing" | "avoid" | "watchlist";
  setup_score: number;
  risk_score: number;
  entry_zone: string;
  stop_loss_zone: string;
  target_zone: string;
  risk_reward?: number | null;
  bullish_reasons: string[];
  bearish_risks: string[];
  invalidation_condition: string;
  data_quality_warning?: string | null;
  not_financial_advice_disclaimer: string;
}

export interface ModuleStatus {
  key: string;
  label: string;
  status: string;
  description: string;
}

export type AITask =
  | "technical_setup"
  | "fundamental_score"
  | "watchlist_reason"
  | "stock_rejected"
  | "risk_reward"
  | "backtest_result"
  | "walk_forward_validation"
  | "overfitting_warning"
  | "no_clear_setup"
  | "weekly_research_mistakes";

export interface AIExplanation {
  task: AITask;
  title: string;
  provider: string;
  summary: string;
  bullish_case: string[];
  bearish_case: string[];
  risks: string[];
  invalidation_condition: string;
  missing_data_note: string;
  coach_actions: string[];
  safety_rules: string[];
  openai_configured?: boolean | null;
}

export interface ReportData {
  generated_at: string;
  filters: Record<string, string | null>;
  summary: Record<string, unknown>;
  reports: Record<string, any>;
  metrics: Record<string, any>;
  reality_check: Array<{ question: string; answer: string; detail: string }>;
  warnings: string[];
}

export interface ProviderStatus {
  name: string;
  label: string;
  enabled: boolean;
  api_key_required: boolean;
  api_key_detected: boolean;
  last_successful_fetch?: string | null;
  error_status?: string | null;
  notes: string;
  default_provider: boolean;
  broker_api: boolean;
  trading_api: boolean;
}

export interface StrategyReadiness {
  strategy_name: string;
  market?: string | null;
  readiness_level: string;
  generated_at: string;
  checklist: Array<{ key: string; label: string; passed: boolean; severity: string }>;
  evidence_summary: Record<string, any>;
  failure_reasons: string[];
  warning_reasons: string[];
  next_improvement_suggestions: string[];
  warning_banner: string;
  allowed_readiness_levels: string[];
}

export interface DashboardRow {
  symbol_id: number;
  symbol: string;
  name?: string | null;
  market: Market;
  asset_type: AssetType;
  latest_price?: number | null;
  daily_change?: number | null;
  trend: "bullish" | "bearish" | "sideways";
  technical_score: number;
  fundamental_score: number;
  risk_score: number;
  setup_status: string;
  data_updated_time?: string | null;
  relative_volume?: number | null;
  warning_badges: string[];
  near_support: boolean;
  near_resistance: boolean;
  near_52_week_high: boolean;
}

export interface DashboardOverview {
  indian_market_overview: Record<string, unknown>;
  us_market_overview: Record<string, unknown>;
  watchlist_summary: Record<string, unknown>;
  top_trending_watchlist_stocks: DashboardRow[];
  weak_watchlist_stocks: DashboardRow[];
  high_volume_movers: DashboardRow[];
  stocks_near_52_week_high: DashboardRow[];
  stocks_near_support: DashboardRow[];
  stocks_near_resistance: DashboardRow[];
  risk_warning_cards: Array<{ symbol: string; label: string; message: string }>;
  data_freshness_status: Record<string, unknown>;
  watchlist_rows: DashboardRow[];
}

export interface TechnicalAnalysis {
  symbol: string;
  name?: string | null;
  market: Market;
  asset_type: AssetType;
  latest_close?: number | null;
  data_points: number;
  data_updated_time?: string | null;
  trend: "bullish" | "bearish" | "sideways";
  moving_average_structure: string;
  momentum_score: number;
  volume_score: number;
  volatility_score: number;
  trend_strength_score: number;
  technical_score: number;
  risk_score: number;
  risk_level: string;
  support_levels: number[];
  resistance_levels: number[];
  breakout_status: string;
  pullback_status: string;
  warning_badges: string[];
  explanation: string;
  indicators: Record<string, number | string | boolean | null | undefined>;
  flags: Record<string, boolean | string | number | null | undefined>;
}

export interface FundamentalAnalysis {
  symbol: string;
  name?: string | null;
  market: Market;
  growth: Record<string, any>;
  profitability: Record<string, any>;
  balance_sheet: Record<string, any>;
  valuation: Record<string, any>;
  quality: Record<string, any>;
  market_strength: Record<string, any>;
  scores: {
    growth_score: number;
    quality_score: number;
    valuation_score: number;
    momentum_score: number;
    risk_score: number;
    final_investing_score: number;
  };
  classification: string;
  red_flags: string[];
  valuation_warnings: string[];
  missing_data: string[];
  explanation: string;
}

export interface StrategyIdea {
  symbol: string;
  market: Market;
  strategy_name: string;
  timeframe: string;
  entry_zone: string;
  stop_loss_zone: string;
  target_1: string;
  target_2: string;
  risk_reward?: number | null;
  setup_score: number;
  confidence_score: number;
  bullish_reasons: string[];
  bearish_risks: string[];
  invalidation_condition: string;
  risk_label: string;
  final_category: string;
  trend: string;
  volume_label: string;
  risk_review?: RiskReview | null;
  not_financial_advice_disclaimer: string;
}

export interface RiskReview {
  symbol?: string | null;
  market?: string | null;
  approved_for_watchlist: boolean;
  rejected_for_watchlist: boolean;
  rejection_reasons: string[];
  warnings: string[];
  risk_score: number;
  volatility_risk: number;
  liquidity_risk: number;
  trend_risk: number;
  event_risk: number;
  data_quality_risk: number;
  risk_reward?: number | null;
  invalidation_condition: string;
  final_risk_label: "low" | "medium" | "high" | "avoid";
  explanation: string;
}

export interface RiskDashboard {
  settings: Record<string, unknown>;
  summary: Record<string, number | boolean | string>;
  reviews: RiskReview[];
}

export interface BacktestRequest {
  strategy_name: string;
  initial_capital: number;
  fixed_position_size: number;
  risk_per_trade_pct: number;
  brokerage_estimate: number;
  slippage_bps: number;
  fees_taxes_bps: number;
  start_date?: string;
  end_date?: string;
  market?: Market | "";
  symbol_universe: string[];
  benchmark_symbol?: string;
  long_only: boolean;
  no_leverage: boolean;
  max_holding_days: number;
}

export interface BacktestTrade {
  symbol: string;
  market: Market;
  entry_date: string;
  exit_date: string;
  entry_price: number;
  exit_price: number;
  quantity: number;
  gross_pnl: number;
  net_pnl: number;
  return_pct: number;
  holding_period_days: number;
  exit_reason: string;
  costs: number;
}

export interface BacktestRun {
  id: number;
  name: string;
  strategy_name: string;
  market?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  parameters: Record<string, unknown>;
  results: Record<string, any>;
  warnings: string[];
  status: string;
  created_at: string;
  trades: BacktestTrade[];
}

export interface BacktestRunSummary {
  id: number;
  name: string;
  strategy_name: string;
  market?: string | null;
  created_at: string;
  status: string;
  results: Record<string, any>;
  warnings: string[];
}

export interface ValidationRequest extends BacktestRequest {
  train_years: number;
  test_years: number;
  rolling_windows: number;
  windows?: Array<{
    train_start: string;
    train_end: string;
    test_start: string;
    test_end: string;
  }>;
}

export interface ValidationRun {
  id: number;
  strategy_name: string;
  market?: string | null;
  walk_forward_results: Array<Record<string, any>>;
  regime_performance: Array<Record<string, any>>;
  parameter_sensitivity: Array<Record<string, any>>;
  sensitivity_summary: Record<string, any>;
  robustness_score: number;
  strategy_status: string;
  overfitting_warnings: string[];
  not_financial_advice_disclaimer: string;
  created_at: string;
}

export interface ValidationRunSummary {
  id: number;
  strategy_name: string;
  market?: string | null;
  robustness_score: number;
  strategy_status: string;
  overfitting_warnings: string[];
  created_at: string;
}

export interface OpportunityRanking {
  symbol: string;
  name?: string | null;
  market: Market;
  asset_type: AssetType;
  latest_price?: number | null;
  trend: string;
  technical_score: number;
  fundamental_score: number;
  risk_score: number;
  strategy_score: number;
  validation_score: number;
  final_opportunity_score: number;
  ranking_category: string;
  approved_for_watchlist: boolean;
  strategy_name: string;
  risk_label: string;
  score_breakdown: Record<string, string>;
  high_reasons: string[];
  low_reasons: string[];
  explanation: string;
  not_financial_advice_disclaimer: string;
}

export interface OpportunityRankingResponse {
  rankings: OpportunityRanking[];
  top_10_ideas: OpportunityRanking[];
  rejected_ideas: Array<OpportunityRanking & { rejection_reasons?: string[] }>;
  validation_context: Record<string, any>;
}

export interface JournalEntryCreate {
  entry_date: string;
  symbol: string;
  market: Market;
  idea_type: "investing" | "swing" | "avoid" | "watchlist" | "rejected";
  strategy?: string;
  setup_score?: number | null;
  risk_score?: number | null;
  technical_summary?: string;
  fundamental_summary?: string;
  reason_for_adding?: string;
  reason_for_rejecting?: string;
  entry_zone_considered?: string;
  stop_loss_zone_considered?: string;
  target_zone_considered?: string;
  future_review_notes?: string;
  mistake_category?: string;
  emotion_category?: string;
  user_notes?: string;
  tags?: string[];
  screenshot_path?: string;
}

export interface JournalEntry extends JournalEntryCreate {
  id: number;
  date: string;
  created_at: string;
  updated_at: string;
}

export interface JournalReview {
  period: string;
  entry_count: number;
  coach_observations: string[];
  mistake_breakdown: Record<string, number>;
  emotion_breakdown: Record<string, number>;
  strategy_review: Array<Record<string, any>>;
  later_price_movement: Array<Record<string, any>>;
}
