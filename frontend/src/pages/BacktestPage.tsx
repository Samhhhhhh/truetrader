import { BrainCircuit, Download, FlaskConical, PlayCircle } from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, BacktestRequest, BacktestRun, BacktestRunSummary, Market } from "../types";

const strategyOptions = [
  "Swing Breakout Watchlist",
  "Trend Pullback Watchlist",
  "Long-Term Quality Momentum Watchlist",
  "Oversold Bounce Watchlist"
];

const defaultRequest: BacktestRequest = {
  strategy_name: "Swing Breakout Watchlist",
  initial_capital: 100000,
  fixed_position_size: 10000,
  risk_per_trade_pct: 1,
  brokerage_estimate: 20,
  slippage_bps: 5,
  fees_taxes_bps: 0,
  start_date: "",
  end_date: "",
  market: "",
  symbol_universe: [],
  benchmark_symbol: "",
  long_only: true,
  no_leverage: true,
  max_holding_days: 20
};

function num(value: unknown) {
  return typeof value === "number" ? value : 0;
}

function csvEscape(value: unknown) {
  const text = String(value ?? "");
  return `"${text.replace(/"/g, '""')}"`;
}

export default function BacktestPage() {
  const [payload, setPayload] = useState<BacktestRequest>(defaultRequest);
  const [symbolsText, setSymbolsText] = useState("");
  const [runs, setRuns] = useState<BacktestRunSummary[]>([]);
  const [activeRun, setActiveRun] = useState<BacktestRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [runsLoading, setRunsLoading] = useState(true);
  const [explanation, setExplanation] = useState<AIExplanation | null>(null);
  const [explaining, setExplaining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function loadRuns() {
      try {
        setRunsLoading(true);
        const response = await api.listBacktestRuns();
        if (!mounted) return;
        setRuns(response);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load backtest runs.");
      } finally {
        if (mounted) setRunsLoading(false);
      }
    }
    loadRuns();
    return () => {
      mounted = false;
    };
  }, []);

  async function runBacktest(event: FormEvent) {
    event.preventDefault();
    try {
      setLoading(true);
      const request = {
        ...payload,
        symbol_universe: symbolsText.split(",").map((item) => item.trim()).filter(Boolean)
      };
      const result = await api.runBacktest(request);
      setActiveRun(result);
      setExplanation(null);
      setRuns(await api.listBacktestRuns());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to run backtest.");
    } finally {
      setLoading(false);
    }
  }

  async function loadRun(runId: number) {
    try {
      setLoading(true);
      setActiveRun(await api.getBacktestRun(runId));
      setExplanation(null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load selected run.");
    } finally {
      setLoading(false);
    }
  }

  function exportTrades() {
    if (!activeRun) return;
    const header = ["symbol", "market", "entry_date", "exit_date", "entry_price", "exit_price", "quantity", "gross_pnl", "net_pnl", "return_pct", "exit_reason", "costs"];
    const rows = activeRun.trades.map((trade) => header.map((key) => (trade as unknown as Record<string, unknown>)[key]));
    const csv = [header, ...rows].map((row) => row.map(csvEscape).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `truetrader-backtest-${activeRun.id}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  async function explainBacktest() {
    if (!activeRun) return;
    try {
      setExplaining(true);
      setExplanation(await api.explain("backtest_result", activeRun as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to explain backtest.");
    } finally {
      setExplaining(false);
    }
  }

  const equityCurve = (activeRun?.results.equity_curve ?? []).filter((point: any) => point.date);
  const drawdownCurve = useMemo(() => {
    let peak = 0;
    return equityCurve.map((point: any) => {
      peak = Math.max(peak, Number(point.equity));
      const drawdown = peak ? ((Number(point.equity) - peak) / peak) * 100 : 0;
      return { date: point.date, drawdown: Number(drawdown.toFixed(2)) };
    });
  }, [equityCurve]);

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Research-only backtesting</span>
            <h2>Backtest Configuration</h2>
          </div>
          <div className="mode-pill">Long-only / no leverage</div>
        </div>
        <form className="backtest-form" onSubmit={runBacktest}>
          <select value={payload.strategy_name} onChange={(event) => setPayload({ ...payload, strategy_name: event.target.value })} aria-label="Strategy">
            {strategyOptions.map((strategy) => <option key={strategy} value={strategy}>{strategy}</option>)}
          </select>
          <input type="number" value={payload.initial_capital} onChange={(event) => setPayload({ ...payload, initial_capital: Number(event.target.value) })} aria-label="Initial capital" />
          <input type="number" value={payload.fixed_position_size} onChange={(event) => setPayload({ ...payload, fixed_position_size: Number(event.target.value) })} aria-label="Fixed position size" />
          <input type="number" value={payload.risk_per_trade_pct} onChange={(event) => setPayload({ ...payload, risk_per_trade_pct: Number(event.target.value) })} aria-label="Risk per trade" />
          <input type="number" value={payload.brokerage_estimate} onChange={(event) => setPayload({ ...payload, brokerage_estimate: Number(event.target.value) })} aria-label="Brokerage estimate" />
          <input type="number" value={payload.slippage_bps} onChange={(event) => setPayload({ ...payload, slippage_bps: Number(event.target.value) })} aria-label="Slippage bps" />
          <input type="number" value={payload.fees_taxes_bps} onChange={(event) => setPayload({ ...payload, fees_taxes_bps: Number(event.target.value) })} aria-label="Fees taxes bps" />
          <input type="date" value={payload.start_date} onChange={(event) => setPayload({ ...payload, start_date: event.target.value })} aria-label="Start date" />
          <input type="date" value={payload.end_date} onChange={(event) => setPayload({ ...payload, end_date: event.target.value })} aria-label="End date" />
          <select value={payload.market} onChange={(event) => setPayload({ ...payload, market: event.target.value as Market | "" })} aria-label="Market">
            <option value="">All markets</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <input value={symbolsText} onChange={(event) => setSymbolsText(event.target.value)} placeholder="Optional symbols: AAPL, MSFT" aria-label="Symbol universe" />
          <input type="number" value={payload.max_holding_days} onChange={(event) => setPayload({ ...payload, max_holding_days: Number(event.target.value) })} aria-label="Max holding days" />
          <label className="check-row"><input type="checkbox" checked={payload.long_only} onChange={(event) => setPayload({ ...payload, long_only: event.target.checked })} /> Long-only</label>
          <label className="check-row"><input type="checkbox" checked={payload.no_leverage} onChange={(event) => setPayload({ ...payload, no_leverage: event.target.checked })} /> No leverage</label>
          <button className="primary-button" disabled={loading} type="submit">
            <PlayCircle size={16} />
            Run Research Backtest
          </button>
        </form>
      </section>

      {loading && <LoadingState message="Running historical strategy research with next-candle execution." />}

      {activeRun ? (
        <>
          <section className="metric-grid">
            <div className="metric-card"><FlaskConical size={20} /><span>Total return</span><strong>{num(activeRun.results.total_return).toFixed(2)}%</strong></div>
            <div className="metric-card"><FlaskConical size={20} /><span>CAGR</span><strong>{num(activeRun.results.cagr).toFixed(2)}%</strong></div>
            <div className="metric-card"><FlaskConical size={20} /><span>Max drawdown</span><strong>{num(activeRun.results.max_drawdown).toFixed(2)}%</strong></div>
            <div className="metric-card"><FlaskConical size={20} /><span>Trades</span><strong>{num(activeRun.results.number_of_trades).toFixed(0)}</strong></div>
          </section>

          <section className="panel">
            <div className="section-heading">
              <div>
                <span className="eyebrow">{activeRun.strategy_name}</span>
                <h2>Backtest Results Dashboard</h2>
              </div>
              <button className="secondary-button" onClick={exportTrades} type="button">
                <Download size={16} />
                Export Trades
              </button>
              <button className="secondary-button" onClick={explainBacktest} disabled={explaining} type="button">
                <BrainCircuit size={16} />
                Explain this backtest
              </button>
            </div>
            <div className="warning-card-grid">
              {activeRun.warnings.map((warning) => (
                <div className="warning-card" key={warning}>
                  <FlaskConical size={18} />
                  <div><strong>Research warning</strong><p>{warning}</p></div>
                </div>
              ))}
            </div>
          </section>
          <AIExplanationCard explanation={explanation} />

          <section className="two-column">
            <div className="chart-panel">
              <h2>Equity Curve</h2>
              <ResponsiveContainer width="100%" height={300}>
                <AreaChart data={equityCurve}>
                  <CartesianGrid stroke="#1f2b36" vertical={false} />
                  <XAxis dataKey="date" minTickGap={34} stroke="#7b8794" />
                  <YAxis stroke="#7b8794" />
                  <Tooltip contentStyle={{ background: "#101820", border: "1px solid #27333f", borderRadius: 8, color: "#e6edf3" }} />
                  <Area dataKey="equity" fill="#46d39a33" stroke="#46d39a" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <div className="chart-panel">
              <h2>Drawdown</h2>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={drawdownCurve}>
                  <CartesianGrid stroke="#1f2b36" vertical={false} />
                  <XAxis dataKey="date" minTickGap={34} stroke="#7b8794" />
                  <YAxis stroke="#7b8794" />
                  <Tooltip contentStyle={{ background: "#101820", border: "1px solid #27333f", borderRadius: 8, color: "#e6edf3" }} />
                  <Line dataKey="drawdown" dot={false} stroke="#ff7b72" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="panel">
            <div className="section-heading"><h2>Trade List</h2></div>
            {activeRun.trades.length === 0 ? (
              <EmptyState title="No trades" message="No historical research trades matched the selected rules." />
            ) : (
              <div className="trade-table">
                <div className="trade-row trade-head">
                  <span>Symbol</span><span>Entry</span><span>Exit</span><span>Entry Px</span><span>Exit Px</span><span>Qty</span><span>Net PnL</span><span>Reason</span>
                </div>
                {activeRun.trades.map((trade, index) => (
                  <div className="trade-row" key={`${trade.symbol}-${trade.entry_date}-${index}`}>
                    <span data-label="Symbol">{trade.symbol}</span>
                    <span data-label="Entry">{trade.entry_date}</span>
                    <span data-label="Exit">{trade.exit_date}</span>
                    <span data-label="Entry Px">{trade.entry_price.toFixed(2)}</span>
                    <span data-label="Exit Px">{trade.exit_price.toFixed(2)}</span>
                    <span data-label="Qty">{trade.quantity.toFixed(2)}</span>
                    <span data-label="Net PnL" className={trade.net_pnl < 0 ? "negative" : "positive"}>{trade.net_pnl.toFixed(2)}</span>
                    <span data-label="Reason">{trade.exit_reason}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      ) : null}

      <section className="panel">
        <div className="section-heading"><h2>Strategy Comparison</h2></div>
        {runsLoading ? (
          <LoadingState message="Loading saved backtest runs." />
        ) : runs.length === 0 ? (
          <EmptyState title="No saved runs" message="Run a backtest to compare strategies." />
        ) : (
          <div className="comparison-table">
            <div className="comparison-row comparison-head">
              <span>Run</span><span>Strategy</span><span>Return</span><span>Drawdown</span><span>Trades</span><span>Status</span>
            </div>
            {runs.map((run) => (
              <button className="comparison-row" key={run.id} onClick={() => loadRun(run.id)} type="button">
                <span>#{run.id}</span>
                <span>{run.strategy_name}</span>
                <span>{num(run.results.total_return).toFixed(2)}%</span>
                <span>{num(run.results.max_drawdown).toFixed(2)}%</span>
                <span>{num(run.results.number_of_trades).toFixed(0)}</span>
                <span>{run.status}</span>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
