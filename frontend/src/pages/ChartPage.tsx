import { RefreshCcw } from "lucide-react";
import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

import { api } from "../api/client";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { CandleRead, LatestPriceRead, TechnicalAnalysis, Timeframe, WatchlistRead } from "../types";

const timeframes: Timeframe[] = ["daily", "weekly", "monthly"];

export default function ChartPage() {
  const [watchlist, setWatchlist] = useState<WatchlistRead | null>(null);
  const [selectedSymbolId, setSelectedSymbolId] = useState<number | null>(null);
  const [timeframe, setTimeframe] = useState<Timeframe>("daily");
  const [candles, setCandles] = useState<CandleRead[]>([]);
  const [latest, setLatest] = useState<LatestPriceRead | null>(null);
  const [technical, setTechnical] = useState<TechnicalAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [chartLoading, setChartLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function loadWatchlist() {
      try {
        setLoading(true);
        const response = await api.getDefaultWatchlist();
        if (!mounted) return;
        setWatchlist(response);
        setSelectedSymbolId(response.items[0]?.symbol.id ?? null);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load chart symbols.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    loadWatchlist();
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    const symbolId = Number(selectedSymbolId);
    if (!Number.isFinite(symbolId) || symbolId <= 0) return;
    let mounted = true;
    async function loadChart() {
      try {
        setChartLoading(true);
        const selected = watchlist?.items.find((item) => item.symbol.id === symbolId)?.symbol;
        const [candleResponse, latestResponse, technicalResponse] = await Promise.all([
          api.getCandles(symbolId, timeframe, 600),
          api.getLatestPrice(symbolId).catch(() => null),
          selected ? api.getTechnicalAnalysis(selected.symbol, selected.market).catch(() => null) : Promise.resolve(null)
        ]);
        if (!mounted) return;
        setCandles(candleResponse);
        setLatest(latestResponse);
        setTechnical(technicalResponse);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load candles.");
      } finally {
        if (mounted) setChartLoading(false);
      }
    }
    loadChart();
    return () => {
      mounted = false;
    };
  }, [selectedSymbolId, timeframe, watchlist]);

  const selectedSymbol = watchlist?.items.find((item) => item.symbol.id === selectedSymbolId)?.symbol;
  const chartData = candles.map((candle) => ({
    date: candle.date,
    close: candle.adjusted_close ?? candle.close,
    volume: candle.volume ?? 0
  }));

  async function refreshChartSymbol() {
    const symbolId = Number(selectedSymbolId);
    if (!Number.isFinite(symbolId) || symbolId <= 0) return;
    try {
      setChartLoading(true);
      await api.refreshSymbol(symbolId, timeframe);
      const selected = watchlist?.items.find((item) => item.symbol.id === symbolId)?.symbol;
      const [candleResponse, latestResponse, technicalResponse] = await Promise.all([
        api.getCandles(symbolId, timeframe, 600),
        api.getLatestPrice(symbolId).catch(() => null),
        selected ? api.getTechnicalAnalysis(selected.symbol, selected.market).catch(() => null) : Promise.resolve(null)
      ]);
      setCandles(candleResponse);
      setLatest(latestResponse);
      setTechnical(technicalResponse);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to refresh chart data.");
    } finally {
      setChartLoading(false);
    }
  }

  if (loading) return <LoadingState message="Loading symbols for charting." />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="chart-controls">
          <select
            aria-label="Select symbol"
            value={selectedSymbolId ?? ""}
            onChange={(event) => setSelectedSymbolId(Number(event.target.value))}
          >
            {watchlist?.items.map((item) => (
              <option key={item.symbol.id} value={item.symbol.id}>
                {item.symbol.symbol} - {item.symbol.market}
              </option>
            ))}
          </select>

          <div className="segmented-control">
            {timeframes.map((item) => (
              <button
                className={timeframe === item ? "active" : ""}
                key={item}
                onClick={() => setTimeframe(item)}
                type="button"
              >
                {item}
              </button>
            ))}
          </div>

          <button
            className="secondary-button"
            disabled={!selectedSymbolId || chartLoading}
            onClick={refreshChartSymbol}
            type="button"
          >
            <RefreshCcw size={16} className={chartLoading ? "spin" : ""} />
            Refresh
          </button>
        </div>
      </section>

      <section className="chart-panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">{selectedSymbol?.provider_symbol ?? "No symbol selected"}</span>
            <h2>{selectedSymbol?.name ?? selectedSymbol?.symbol ?? "Price Chart"}</h2>
          </div>
          {latest && (
            <div className="latest-price">
              <span>Latest</span>
              <strong>{latest.price?.toLocaleString(undefined, { maximumFractionDigits: 2 }) ?? "N/A"}</strong>
            </div>
          )}
        </div>

        {chartLoading ? (
          <LoadingState message="Loading stored candles." />
        ) : chartData.length === 0 ? (
          <EmptyState title="No candles stored" message="Refresh this symbol to fetch historical candles." />
        ) : (
          <ResponsiveContainer width="100%" height={420}>
            <AreaChart data={chartData} margin={{ top: 12, right: 24, left: 0, bottom: 8 }}>
              <defs>
                <linearGradient id="priceFill" x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0%" stopColor="#46d39a" stopOpacity={0.36} />
                  <stop offset="100%" stopColor="#46d39a" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#1f2b36" vertical={false} />
              <XAxis dataKey="date" minTickGap={36} stroke="#7b8794" tickLine={false} />
              <YAxis domain={["auto", "auto"]} stroke="#7b8794" tickLine={false} width={68} />
              <Tooltip
                contentStyle={{
                  background: "#101820",
                  border: "1px solid #27333f",
                  borderRadius: 8,
                  color: "#e6edf3"
                }}
              />
              <Area
                dataKey="close"
                fill="url(#priceFill)"
                name="Close"
                stroke="#46d39a"
                strokeWidth={2}
                type="monotone"
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </section>

      {technical && (
        <section className="panel">
          <div className="section-heading">
            <div>
              <span className="eyebrow">Stock detail technical section</span>
              <h2>{technical.trend} / {technical.moving_average_structure}</h2>
            </div>
            <div className="score-stack">
              <span>Technical {technical.technical_score.toFixed(1)}</span>
              <span>Risk {technical.risk_score.toFixed(1)}</span>
            </div>
          </div>
          <div className="level-grid">
            <div><span>Support</span><strong>{technical.support_levels.length ? technical.support_levels.join(", ") : "data unavailable"}</strong></div>
            <div><span>Resistance</span><strong>{technical.resistance_levels.length ? technical.resistance_levels.join(", ") : "data unavailable"}</strong></div>
            <div><span>Breakout</span><strong>{technical.breakout_status}</strong></div>
            <div><span>Pullback</span><strong>{technical.pullback_status}</strong></div>
          </div>
          <div className="badge-row">
            {technical.warning_badges.length ? technical.warning_badges.map((badge) => <span className="warning-badge" key={badge}>{badge}</span>) : <span className="status-dot active">no urgent warning</span>}
          </div>
        </section>
      )}
    </div>
  );
}
