import { BrainCircuit, Plus, RefreshCw, Trash2 } from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, AssetType, DashboardOverview, DashboardRow, Market, WatchlistRead } from "../types";

type MarketFilter = "ALL" | Market;
type AssetFilter = "all" | AssetType;
type TrendFilter = "all" | "bullish" | "bearish" | "sideways";
type ScoreFilter = "all" | "high" | "low";
type RiskFilter = "all" | "high" | "low";

function formatPrice(value?: number | null) {
  if (value === undefined || value === null) return "data unavailable";
  return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

function formatPercent(value?: number | null) {
  if (value === undefined || value === null) return "N/A";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

export default function WatchlistPage() {
  const [watchlist, setWatchlist] = useState<WatchlistRead | null>(null);
  const [dashboard, setDashboard] = useState<DashboardOverview | null>(null);
  const [symbol, setSymbol] = useState("");
  const [market, setMarket] = useState<Market>("IN");
  const [assetType, setAssetType] = useState<AssetType>("stock");
  const [providerSymbol, setProviderSymbol] = useState("");
  const [marketFilter, setMarketFilter] = useState<MarketFilter>("ALL");
  const [assetFilter, setAssetFilter] = useState<AssetFilter>("all");
  const [trendFilter, setTrendFilter] = useState<TrendFilter>("all");
  const [scoreFilter, setScoreFilter] = useState<ScoreFilter>("all");
  const [riskFilter, setRiskFilter] = useState<RiskFilter>("all");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [activeSymbolId, setActiveSymbolId] = useState<number | null>(null);
  const [explanation, setExplanation] = useState<AIExplanation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      setLoading(true);
      const [watchlistResponse, dashboardResponse] = await Promise.all([
        api.getDefaultWatchlist(),
        api.getDashboardOverview()
      ]);
      setWatchlist(watchlistResponse);
      setDashboard(dashboardResponse);
      setExplanation(null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load watchlist.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const rows = useMemo(() => {
    const source = dashboard?.watchlist_rows ?? [];
    return source.filter((row) => {
      if (marketFilter !== "ALL" && row.market !== marketFilter) return false;
      if (assetFilter !== "all" && row.asset_type !== assetFilter) return false;
      if (trendFilter !== "all" && row.trend !== trendFilter) return false;
      if (scoreFilter === "high" && row.technical_score < 65) return false;
      if (scoreFilter === "low" && row.technical_score >= 40) return false;
      if (riskFilter === "high" && row.risk_score < 65) return false;
      if (riskFilter === "low" && row.risk_score >= 35) return false;
      return true;
    });
  }, [assetFilter, dashboard, marketFilter, riskFilter, scoreFilter, trendFilter]);

  async function addToWatchlist(event: FormEvent) {
    event.preventDefault();
    if (!watchlist || !symbol.trim()) return;
    try {
      setSubmitting(true);
      setNotice(null);
      const created = await api.addSymbol({
        symbol: symbol.trim(),
        market,
        asset_type: assetType,
        provider_symbol: providerSymbol.trim() || undefined
      });
      await api.addWatchlistItem(watchlist.id, created.id);
      await loadAll();
      setSymbol("");
      setProviderSymbol("");
      setNotice(`${created.symbol} added for manual research.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to add symbol.");
    } finally {
      setSubmitting(false);
    }
  }

  async function refreshSymbol(symbolId: number) {
    try {
      setActiveSymbolId(symbolId);
      setNotice(null);
      const result = await api.refreshSymbol(symbolId);
      await loadAll();
      const warnings = result.warnings.length ? ` Warnings: ${result.warnings.join(" | ")}` : "";
      setNotice(`${result.symbol} refreshed. ${result.candles_upserted} candles upserted.${warnings}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to refresh symbol.");
    } finally {
      setActiveSymbolId(null);
    }
  }

  async function removeSymbol(symbolId: number) {
    if (!watchlist) return;
    try {
      setActiveSymbolId(symbolId);
      await api.removeWatchlistItem(watchlist.id, symbolId);
      await loadAll();
      setNotice("Symbol removed from watchlist.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to remove symbol.");
    } finally {
      setActiveSymbolId(null);
    }
  }

  async function explainWatchlist(row: DashboardRow) {
    try {
      setExplanation(await api.explain("watchlist_reason", row as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to explain watchlist idea.");
    }
  }

  if (loading) return <LoadingState message="Loading watchlist dashboard." />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}
      {notice && <div className="notice">{notice}</div>}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Manual Review</span>
            <h2>{watchlist?.name ?? "Core Watchlist"}</h2>
          </div>
        </div>

        <form className="symbol-form" onSubmit={addToWatchlist}>
          <input aria-label="Symbol" placeholder="RELIANCE, AAPL, SPY" value={symbol} onChange={(event) => setSymbol(event.target.value)} />
          <select aria-label="Market" value={market} onChange={(event) => setMarket(event.target.value as Market)}>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <select aria-label="Asset type" value={assetType} onChange={(event) => setAssetType(event.target.value as AssetType)}>
            <option value="stock">Stock</option>
            <option value="etf">ETF</option>
            <option value="index">Index</option>
          </select>
          <input aria-label="Provider symbol" placeholder="Optional provider symbol" value={providerSymbol} onChange={(event) => setProviderSymbol(event.target.value)} />
          <button className="primary-button" disabled={submitting || !symbol.trim()} type="submit">
            <Plus size={16} />
            Add
          </button>
        </form>
      </section>

      <section className="panel">
        <div className="filter-grid">
          <select value={marketFilter} onChange={(event) => setMarketFilter(event.target.value as MarketFilter)} aria-label="Market filter">
            <option value="ALL">India / US</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <select value={assetFilter} onChange={(event) => setAssetFilter(event.target.value as AssetFilter)} aria-label="Asset filter">
            <option value="all">Stocks / ETFs</option>
            <option value="stock">Stocks</option>
            <option value="etf">ETFs</option>
            <option value="index">Indices</option>
          </select>
          <select value={trendFilter} onChange={(event) => setTrendFilter(event.target.value as TrendFilter)} aria-label="Trend filter">
            <option value="all">Bullish / Bearish / Sideways</option>
            <option value="bullish">Bullish</option>
            <option value="bearish">Bearish</option>
            <option value="sideways">Sideways</option>
          </select>
          <select value={scoreFilter} onChange={(event) => setScoreFilter(event.target.value as ScoreFilter)} aria-label="Score filter">
            <option value="all">High score / Low score</option>
            <option value="high">High score</option>
            <option value="low">Low score</option>
          </select>
          <select value={riskFilter} onChange={(event) => setRiskFilter(event.target.value as RiskFilter)} aria-label="Risk filter">
            <option value="all">High risk / Low risk</option>
            <option value="high">High risk</option>
            <option value="low">Low risk</option>
          </select>
        </div>
      </section>

      <section className="panel">
        {rows.length === 0 ? (
          <EmptyState title="No symbols match" message="Adjust filters or refresh symbols to populate analysis columns." />
        ) : (
          <div className="watchlist-dashboard-table">
            <div className="watchlist-dashboard-row watchlist-dashboard-head">
              <span>Symbol</span>
              <span>Name</span>
              <span>Market</span>
              <span>Latest</span>
              <span>Change</span>
              <span>Trend</span>
              <span>Tech</span>
              <span>Fund</span>
              <span>Risk</span>
              <span>Setup</span>
              <span>Updated</span>
              <span>Actions</span>
            </div>
            {rows.map((row: DashboardRow) => (
              <div className="watchlist-dashboard-row" key={`${row.market}-${row.symbol}`}>
                <span data-label="Symbol">
                  <strong>{row.symbol}</strong>
                  <small>{row.asset_type}</small>
                </span>
                <span data-label="Name">{row.name ?? "data unavailable"}</span>
                <span data-label="Market">{row.market}</span>
                <span data-label="Latest price">{formatPrice(row.latest_price)}</span>
                <span data-label="Daily change" className={row.daily_change && row.daily_change < 0 ? "negative" : "positive"}>
                  {formatPercent(row.daily_change)}
                </span>
                <span data-label="Trend" className={`trend-pill ${row.trend}`}>{row.trend}</span>
                <span data-label="Technical score">{row.technical_score.toFixed(1)}</span>
                <span data-label="Fundamental score">{row.fundamental_score.toFixed(1)}</span>
                <span data-label="Risk score">{row.risk_score.toFixed(1)}</span>
                <span data-label="Setup status">{row.setup_status}</span>
                <span data-label="Updated">{row.data_updated_time ? new Date(row.data_updated_time).toLocaleString() : "data unavailable"}</span>
                <span data-label="Actions" className="row-actions">
                  <button className="icon-button" disabled={activeSymbolId === row.symbol_id} onClick={() => refreshSymbol(row.symbol_id)} title="Refresh market data" type="button">
                    <RefreshCw size={16} className={activeSymbolId === row.symbol_id ? "spin" : ""} />
                  </button>
                  <button className="icon-button" onClick={() => explainWatchlist(row)} title="Why on watchlist" type="button">
                    <BrainCircuit size={16} />
                  </button>
                  <button className="icon-button danger" disabled={activeSymbolId === row.symbol_id} onClick={() => removeSymbol(row.symbol_id)} title="Remove from watchlist" type="button">
                    <Trash2 size={16} />
                  </button>
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
      <AIExplanationCard explanation={explanation} />
    </div>
  );
}
