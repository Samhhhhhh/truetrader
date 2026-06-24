import { AlertTriangle, BrainCircuit, Gauge, LineChart as LineChartIcon, TrendingUp } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, CandleRead, TechnicalAnalysis, WatchlistRead } from "../types";

function movingAverage(values: Array<number | null>, window: number) {
  return values.map((_, index) => {
    if (index + 1 < window) return null;
    const slice = values.slice(index + 1 - window, index + 1).filter((value): value is number => value !== null);
    if (slice.length < window) return null;
    return slice.reduce((sum, value) => sum + value, 0) / window;
  });
}

export default function TechnicalAnalysisPage() {
  const [watchlist, setWatchlist] = useState<WatchlistRead | null>(null);
  const [selected, setSelected] = useState<string>("");
  const [analysis, setAnalysis] = useState<TechnicalAnalysis | null>(null);
  const [candles, setCandles] = useState<CandleRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [explanation, setExplanation] = useState<AIExplanation | null>(null);
  const [explaining, setExplaining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function loadWatchlist() {
      try {
        const response = await api.getDefaultWatchlist();
        if (!mounted) return;
        setWatchlist(response);
        setSelected(response.items[0]?.symbol.symbol ?? "");
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load symbols.");
      }
    }
    loadWatchlist();
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (!selected || !watchlist) return;
    const symbol = watchlist.items.find((item) => item.symbol.symbol === selected)?.symbol;
    if (!symbol) return;
    const symbolText = symbol.symbol;
    const symbolMarket = symbol.market;
    const symbolId = symbol.id;
    let mounted = true;
    async function loadAnalysis() {
      try {
        setLoading(true);
        const [technical, candleResponse] = await Promise.all([
          api.getTechnicalAnalysis(symbolText, symbolMarket),
          api.getCandles(symbolId, "daily", 260)
        ]);
        if (!mounted) return;
        setAnalysis(technical);
        setCandles(candleResponse);
        setExplanation(null);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load technical analysis.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    loadAnalysis();
    return () => {
      mounted = false;
    };
  }, [selected, watchlist]);

  async function explainSetup() {
    if (!analysis) return;
    try {
      setExplaining(true);
      setExplanation(await api.explain("technical_setup", analysis as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to explain setup.");
    } finally {
      setExplaining(false);
    }
  }

  const chartData = useMemo(() => {
    const closes = candles.map((candle) => candle.adjusted_close ?? candle.close ?? null);
    const sma20 = movingAverage(closes, 20);
    const sma50 = movingAverage(closes, 50);
    const sma200 = movingAverage(closes, 200);
    return candles.map((candle, index) => ({
      date: candle.date,
      close: closes[index],
      sma20: sma20[index],
      sma50: sma50[index],
      sma200: sma200[index]
    }));
  }, [candles]);

  if (loading && !analysis) return <LoadingState message="Loading professional technical analysis." />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="chart-controls">
          <select aria-label="Select symbol" value={selected} onChange={(event) => setSelected(event.target.value)}>
            {watchlist?.items.map((item) => (
              <option key={item.symbol.id} value={item.symbol.symbol}>
                {item.symbol.symbol} - {item.symbol.market}
              </option>
            ))}
          </select>
          <div className="mode-pill">Manual Review</div>
          <div className="mode-pill">Research Only</div>
        </div>
      </section>

      {!analysis ? (
        <EmptyState title="No analysis" message="Refresh a symbol to populate technical analysis." />
      ) : (
        <>
          <section className="metric-grid">
            <div className="metric-card">
              <Gauge size={20} />
              <span>Technical score</span>
              <strong>{analysis.technical_score.toFixed(1)}</strong>
            </div>
            <div className="metric-card">
              <TrendingUp size={20} />
              <span>Trend</span>
              <strong>{analysis.trend}</strong>
            </div>
            <div className="metric-card">
              <LineChartIcon size={20} />
              <span>Trend strength</span>
              <strong>{analysis.trend_strength_score.toFixed(1)}</strong>
            </div>
            <div className="metric-card">
              <AlertTriangle size={20} />
              <span>Risk level</span>
              <strong>{analysis.risk_level}</strong>
            </div>
          </section>

          <section className="chart-panel">
            <div className="section-heading">
              <div>
                <span className="eyebrow">{analysis.symbol}</span>
                <h2>Price With Moving Averages</h2>
              </div>
            </div>
            {chartData.length === 0 ? (
              <EmptyState title="No candles" message="Refresh this symbol to draw the technical chart." />
            ) : (
              <ResponsiveContainer width="100%" height={390}>
                <LineChart data={chartData} margin={{ top: 12, right: 20, bottom: 8, left: 0 }}>
                  <CartesianGrid stroke="#1f2b36" vertical={false} />
                  <XAxis dataKey="date" minTickGap={36} stroke="#7b8794" tickLine={false} />
                  <YAxis domain={["auto", "auto"]} stroke="#7b8794" tickLine={false} width={66} />
                  <Tooltip contentStyle={{ background: "#101820", border: "1px solid #27333f", borderRadius: 8, color: "#e6edf3" }} />
                  <Line dataKey="close" dot={false} stroke="#46d39a" strokeWidth={2} />
                  <Line dataKey="sma20" dot={false} stroke="#78a9ff" strokeWidth={1.5} />
                  <Line dataKey="sma50" dot={false} stroke="#ffce7a" strokeWidth={1.5} />
                  <Line dataKey="sma200" dot={false} stroke="#ff7b72" strokeWidth={1.5} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <h2>Breakout / Pullback</h2>
              <div className="stacked-facts">
                <span>Breakout status: <strong>{analysis.breakout_status}</strong></span>
                <span>Pullback status: <strong>{analysis.pullback_status}</strong></span>
                <span>MA structure: <strong>{analysis.moving_average_structure}</strong></span>
              </div>
            </article>
            <article className="panel">
              <h2>Support / Resistance</h2>
              <div className="level-grid">
                <div>
                  <span>Support</span>
                  <strong>{analysis.support_levels.length ? analysis.support_levels.join(", ") : "data unavailable"}</strong>
                </div>
                <div>
                  <span>Resistance</span>
                  <strong>{analysis.resistance_levels.length ? analysis.resistance_levels.join(", ") : "data unavailable"}</strong>
                </div>
              </div>
            </article>
            <article className="panel">
              <h2>Warning Badges</h2>
              <div className="badge-row">
                {analysis.warning_badges.length ? (
                  analysis.warning_badges.map((badge) => <span className="warning-badge" key={badge}>{badge}</span>)
                ) : (
                  <span className="status-dot active">no urgent warning</span>
                )}
              </div>
            </article>
            <article className="panel">
              <div className="section-heading">
                <h2>Explanation</h2>
                <button className="secondary-button" onClick={explainSetup} disabled={explaining} type="button">
                  <BrainCircuit size={16} />
                  Explain this setup
                </button>
              </div>
              <p className="body-copy">{analysis.explanation}</p>
            </article>
          </section>
          <AIExplanationCard explanation={explanation} />
        </>
      )}
    </div>
  );
}
