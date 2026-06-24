import type {
  AssetType,
  AIExplanation,
  AITask,
  BacktestRequest,
  BacktestRun,
  BacktestRunSummary,
  CandleRead,
  DashboardOverview,
  FundamentalAnalysis,
  IdeaRead,
  JournalEntry,
  JournalEntryCreate,
  JournalReview,
  LatestPriceRead,
  Market,
  MarketOverview,
  ModuleStatus,
  OpportunityRankingResponse,
  ProviderStatus,
  RefreshResult,
  ReportData,
  RiskDashboard,
  RiskReview,
  StrategyReadiness,
  StrategyIdea,
  SymbolRead,
  TechnicalAnalysis,
  Timeframe,
  ValidationRequest,
  ValidationRun,
  ValidationRunSummary,
  WatchlistRead
} from "../types";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.PROD ? "/api" : "http://localhost:8000/api");

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers ?? {})
    },
    ...options
  });

  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      message = body.detail ?? message;
    } catch {
      // Keep the HTTP status message when the server returns no JSON body.
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export const api = {
  baseUrl: API_BASE,
  explain: (task: AITask, context: Record<string, unknown>, provider?: string) =>
    request<AIExplanation>("/ai/explain", {
      method: "POST",
      body: JSON.stringify({ task, context, provider })
    }),
  getReports: (params: Record<string, string | undefined> = {}) => {
    const search = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value) search.set(key, value);
    });
    const query = search.toString();
    return request<ReportData>(`/reports${query ? `?${query}` : ""}`);
  },
  getReportsExportUrl: (params: Record<string, string | undefined> = {}) => {
    const search = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value) search.set(key, value);
    });
    const query = search.toString();
    return `${API_BASE}/reports/export.csv${query ? `?${query}` : ""}`;
  },
  getProviderStatuses: () => request<ProviderStatus[]>("/providers/status"),
  getStrategyReadiness: (params: { strategy_name?: string; market?: Market | "" } = {}) => {
    const search = new URLSearchParams();
    if (params.strategy_name) search.set("strategy_name", params.strategy_name);
    if (params.market) search.set("market", params.market);
    const query = search.toString();
    return request<StrategyReadiness>(`/strategy-readiness${query ? `?${query}` : ""}`);
  },
  getOverview: () => request<MarketOverview>("/market/overview"),
  getDashboardOverview: () => request<DashboardOverview>("/dashboard/overview"),
  getIdeas: (watchlistId?: number) =>
    request<IdeaRead[]>(watchlistId ? `/ideas?watchlist_id=${watchlistId}` : "/ideas"),
  getTechnicalAnalysis: (symbol: string, market?: Market) =>
    request<TechnicalAnalysis>(`/analysis/technical/${encodeURIComponent(symbol)}${market ? `?market=${market}` : ""}`),
  getFundamentalAnalysis: (symbol: string, market?: Market) =>
    request<FundamentalAnalysis>(`/analysis/fundamental/${encodeURIComponent(symbol)}${market ? `?market=${market}` : ""}`),
  getScannerIdeas: (params: { market?: Market; strategy?: string } = {}) => {
    const search = new URLSearchParams();
    if (params.market) search.set("market", params.market);
    if (params.strategy) search.set("strategy", params.strategy);
    const query = search.toString();
    return request<StrategyIdea[]>(`/scanner/ideas${query ? `?${query}` : ""}`);
  },
  getRiskDashboard: (market?: Market) =>
    request<RiskDashboard>(`/risk/dashboard${market ? `?market=${market}` : ""}`),
  getRiskSettings: () => request<Record<string, unknown>>("/risk/settings"),
  getRiskReview: (symbol: string, market?: Market) =>
    request<RiskReview>(`/risk/review/${encodeURIComponent(symbol)}${market ? `?market=${market}` : ""}`),
  runBacktest: (payload: BacktestRequest) =>
    request<BacktestRun>("/backtests/run", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        market: payload.market || undefined,
        start_date: payload.start_date || undefined,
        end_date: payload.end_date || undefined,
        benchmark_symbol: payload.benchmark_symbol || undefined
      })
    }),
  listBacktestRuns: () => request<BacktestRunSummary[]>("/backtests/runs"),
  getBacktestRun: (runId: number) => request<BacktestRun>(`/backtests/runs/${runId}`),
  runValidation: (payload: ValidationRequest) =>
    request<ValidationRun>("/validation/walk-forward", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        market: payload.market || undefined,
        start_date: payload.start_date || undefined,
        end_date: payload.end_date || undefined,
        benchmark_symbol: payload.benchmark_symbol || undefined,
        windows: payload.windows ?? []
      })
    }),
  listValidations: () => request<ValidationRunSummary[]>("/validation/latest"),
  getOpportunityRankings: (market?: Market) =>
    request<OpportunityRankingResponse>(`/opportunities/rankings${market ? `?market=${market}` : ""}`),
  listJournalEntries: (params: { symbol?: string; market?: Market } = {}) => {
    const search = new URLSearchParams();
    if (params.symbol) search.set("symbol", params.symbol);
    if (params.market) search.set("market", params.market);
    const query = search.toString();
    return request<JournalEntry[]>(`/journal/entries${query ? `?${query}` : ""}`);
  },
  createJournalEntry: (payload: JournalEntryCreate) =>
    request<JournalEntry>("/journal/entries", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  getJournalReview: (period: "weekly" | "monthly") => request<JournalReview>(`/journal/review/${period}`),
  getJournalExportUrl: () => `${API_BASE}/journal/export.csv`,
  getModules: () => request<ModuleStatus[]>("/modules"),
  getDefaultWatchlist: () => request<WatchlistRead>("/watchlists/default"),
  addSymbol: (payload: {
    symbol: string;
    market: Market;
    asset_type: AssetType;
    provider_symbol?: string;
    name?: string;
  }) =>
    request<SymbolRead>("/symbols", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  addWatchlistItem: (watchlistId: number, symbolId: number) =>
    request<WatchlistRead>(`/watchlists/${watchlistId}/items`, {
      method: "POST",
      body: JSON.stringify({ symbol_id: symbolId })
    }),
  removeWatchlistItem: (watchlistId: number, symbolId: number) =>
    request<void>(`/watchlists/${watchlistId}/items/${symbolId}`, {
      method: "DELETE"
    }),
  refreshSymbol: (symbolId: number, timeframe?: Timeframe) =>
    request<RefreshResult>(
      `/symbols/${symbolId}/refresh${timeframe ? `?timeframe=${timeframe}` : ""}`,
      { method: "POST" }
    ),
  getCandles: (symbolId: number, timeframe: Timeframe = "daily", limit = 365) =>
    request<CandleRead[]>(`/symbols/${symbolId}/candles?timeframe=${timeframe}&limit=${limit}`),
  getLatestPrice: (symbolId: number) => request<LatestPriceRead>(`/symbols/${symbolId}/latest`)
};
