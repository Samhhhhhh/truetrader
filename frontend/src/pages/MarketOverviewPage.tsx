import { Activity, AlertTriangle, BarChart2, Clock3, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "../api/client";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { DashboardOverview, DashboardRow } from "../types";

function formatNumber(value: unknown) {
  return typeof value === "number" ? value.toFixed(value % 1 === 0 ? 0 : 1) : "0";
}

function formatPrice(value?: number | null) {
  if (value === undefined || value === null) return "data unavailable";
  return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

function formatPercent(value?: number | null) {
  if (value === undefined || value === null) return "N/A";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

function MarketCard({ title, data }: { title: string; data: Record<string, unknown> }) {
  return (
    <article className="market-card">
      <div className="market-card-title">
        <BarChart2 size={18} />
        <span>{title}</span>
      </div>
      <strong>{formatNumber(data.average_technical_score)}</strong>
      <div className="mini-stat-grid">
        <span>Bullish {formatNumber(data.bullish)}</span>
        <span>Bearish {formatNumber(data.bearish)}</span>
        <span>Sideways {formatNumber(data.sideways)}</span>
        <span>{formatNumber(data.symbols)} symbols</span>
      </div>
      <em>Research Only</em>
    </article>
  );
}

function SymbolList({ title, rows, empty }: { title: string; rows: DashboardRow[]; empty: string }) {
  return (
    <section className="panel mini-list-panel">
      <div className="section-heading">
        <h2>{title}</h2>
      </div>
      {rows.length === 0 ? (
        <EmptyState title="No matches" message={empty} />
      ) : (
        <div className="compact-symbol-list">
          {rows.map((row) => (
            <div className="compact-symbol-row" key={`${title}-${row.market}-${row.symbol}`}>
              <div>
                <strong>{row.symbol}</strong>
                <small>{row.name ?? row.market}</small>
              </div>
              <div>
                <span className={`trend-pill ${row.trend}`}>{row.trend}</span>
                <small>{row.technical_score.toFixed(1)} tech</small>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export default function MarketOverviewPage() {
  const [dashboard, setDashboard] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      try {
        setLoading(true);
        setDashboard(await api.getDashboardOverview());
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load dashboard.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, []);

  if (loading) return <LoadingState message="Loading market overview and watchlist analytics." />;
  if (error) return <ErrorState message={error} />;
  if (!dashboard) return <EmptyState title="No dashboard data" message="Refresh watchlist data to populate the dashboard." />;

  const summary = dashboard.watchlist_summary;
  const freshness = dashboard.data_freshness_status;

  return (
    <div className="page-stack">
      <section className="dashboard-hero-grid">
        <MarketCard title="Indian Market Overview" data={dashboard.indian_market_overview} />
        <MarketCard title="US Market Overview" data={dashboard.us_market_overview} />
        <article className="market-card">
          <div className="market-card-title">
            <Activity size={18} />
            <span>Watchlist Summary</span>
          </div>
          <strong>{formatNumber(summary.total)}</strong>
          <div className="mini-stat-grid">
            <span>Bullish {formatNumber(summary.bullish)}</span>
            <span>Bearish {formatNumber(summary.bearish)}</span>
            <span>Sideways {formatNumber(summary.sideways)}</span>
            <span>Manual Review</span>
          </div>
          <em>Watchlist Idea</em>
        </article>
        <article className="market-card">
          <div className="market-card-title">
            <Clock3 size={18} />
            <span>Data Freshness</span>
          </div>
          <strong>{String(freshness.status ?? "missing data")}</strong>
          <div className="mini-stat-grid">
            <span>Stale {formatNumber(freshness.stale_symbols)}</span>
            <span>Missing {formatNumber(freshness.missing_symbols)}</span>
          </div>
          <em>Risk Warning</em>
        </article>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Risk controls</span>
            <h2>Warning Cards</h2>
          </div>
        </div>
        {dashboard.risk_warning_cards.length === 0 ? (
          <div className="safe-strip">
            <ShieldCheck size={18} />
            <span>No urgent rule-based risk warnings in the stored watchlist.</span>
          </div>
        ) : (
          <div className="warning-card-grid">
            {dashboard.risk_warning_cards.map((card) => (
              <div className="warning-card" key={`${card.symbol}-${card.message}`}>
                <AlertTriangle size={18} />
                <div>
                  <strong>{card.symbol}</strong>
                  <span>{card.label}</span>
                  <p>{card.message}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="dashboard-list-grid">
        <SymbolList title="Top Trending Watchlist Stocks" rows={dashboard.top_trending_watchlist_stocks} empty="Refresh candles to rank trend strength." />
        <SymbolList title="Weak Watchlist Stocks" rows={dashboard.weak_watchlist_stocks} empty="No weak symbols detected yet." />
        <SymbolList title="High-Volume Movers" rows={dashboard.high_volume_movers} empty="No relative-volume movers yet." />
        <SymbolList title="Stocks Near 52-Week High" rows={dashboard.stocks_near_52_week_high} empty="No stored symbols are near 52-week highs." />
        <SymbolList title="Stocks Near Support" rows={dashboard.stocks_near_support} empty="No stored symbols are near support." />
        <SymbolList title="Stocks Near Resistance" rows={dashboard.stocks_near_resistance} empty="No stored symbols are near resistance." />
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Watchlist dashboard</span>
            <h2>Research Snapshot</h2>
          </div>
        </div>
        <div className="responsive-research-table">
          <div className="research-table-row research-table-head">
            <span>Symbol</span>
            <span>Price</span>
            <span>Change</span>
            <span>Trend</span>
            <span>Setup</span>
          </div>
          {dashboard.watchlist_rows.map((row) => (
            <div className="research-table-row" key={`snapshot-${row.market}-${row.symbol}`}>
              <span>
                <strong>{row.symbol}</strong>
                <small>{row.market} / {row.asset_type}</small>
              </span>
              <span>{formatPrice(row.latest_price)}</span>
              <span className={row.daily_change && row.daily_change < 0 ? "negative" : "positive"}>{formatPercent(row.daily_change)}</span>
              <span className={`trend-pill ${row.trend}`}>{row.trend}</span>
              <span>{row.setup_status}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
