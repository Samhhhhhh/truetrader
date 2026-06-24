import { AlertTriangle, BrainCircuit, FlaskConical, PlayCircle } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, Market, ValidationRequest, ValidationRun, ValidationRunSummary } from "../types";

const strategies = [
  "Swing Breakout Watchlist",
  "Trend Pullback Watchlist",
  "Long-Term Quality Momentum Watchlist",
  "Oversold Bounce Watchlist"
];

const defaultRequest: ValidationRequest = {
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
  max_holding_days: 20,
  train_years: 4,
  test_years: 1,
  rolling_windows: 3,
  windows: []
};

function num(value: unknown) {
  return typeof value === "number" ? value : 0;
}

export default function StrategyValidationPage() {
  const [payload, setPayload] = useState<ValidationRequest>(defaultRequest);
  const [symbolsText, setSymbolsText] = useState("");
  const [activeRun, setActiveRun] = useState<ValidationRun | null>(null);
  const [runs, setRuns] = useState<ValidationRunSummary[]>([]);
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
        const response = await api.listValidations();
        if (mounted) setRuns(response);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load validations.");
      } finally {
        if (mounted) setRunsLoading(false);
      }
    }
    loadRuns();
    return () => {
      mounted = false;
    };
  }, []);

  async function runValidation(event: FormEvent) {
    event.preventDefault();
    try {
      setLoading(true);
      const request = {
        ...payload,
        symbol_universe: symbolsText.split(",").map((item) => item.trim()).filter(Boolean)
      };
      const response = await api.runValidation(request);
      setActiveRun(response);
      setExplanation(null);
      setRuns(await api.listValidations());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to run validation.");
    } finally {
      setLoading(false);
    }
  }

  async function explainValidation() {
    if (!activeRun) return;
    try {
      setExplaining(true);
      setExplanation(await api.explain("walk_forward_validation", activeRun as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to explain validation.");
    } finally {
      setExplaining(false);
    }
  }

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Serious strategy validation</span>
            <h2>Walk-Forward Configuration</h2>
          </div>
          <div className="mode-pill">Out-of-sample / research only</div>
        </div>
        <form className="backtest-form" onSubmit={runValidation}>
          <select value={payload.strategy_name} onChange={(event) => setPayload({ ...payload, strategy_name: event.target.value })} aria-label="Strategy">
            {strategies.map((strategy) => <option key={strategy} value={strategy}>{strategy}</option>)}
          </select>
          <select value={payload.market} onChange={(event) => setPayload({ ...payload, market: event.target.value as Market | "" })} aria-label="Market">
            <option value="">All markets</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <input value={symbolsText} onChange={(event) => setSymbolsText(event.target.value)} placeholder="Optional symbols: AAPL, RELIANCE" aria-label="Symbols" />
          <input type="number" value={payload.train_years} onChange={(event) => setPayload({ ...payload, train_years: Number(event.target.value) })} aria-label="Train years" />
          <input type="number" value={payload.test_years} onChange={(event) => setPayload({ ...payload, test_years: Number(event.target.value) })} aria-label="Test years" />
          <input type="number" value={payload.rolling_windows} onChange={(event) => setPayload({ ...payload, rolling_windows: Number(event.target.value) })} aria-label="Rolling windows" />
          <input type="number" value={payload.risk_per_trade_pct} onChange={(event) => setPayload({ ...payload, risk_per_trade_pct: Number(event.target.value) })} aria-label="Risk assumption" />
          <input type="number" value={payload.max_holding_days} onChange={(event) => setPayload({ ...payload, max_holding_days: Number(event.target.value) })} aria-label="Max holding days" />
          <input type="number" value={payload.slippage_bps} onChange={(event) => setPayload({ ...payload, slippage_bps: Number(event.target.value) })} aria-label="Slippage bps" />
          <input type="number" value={payload.fees_taxes_bps} onChange={(event) => setPayload({ ...payload, fees_taxes_bps: Number(event.target.value) })} aria-label="Fees taxes bps" />
          <label className="check-row"><input type="checkbox" checked={payload.long_only} onChange={(event) => setPayload({ ...payload, long_only: event.target.checked })} /> Long-only</label>
          <label className="check-row"><input type="checkbox" checked={payload.no_leverage} onChange={(event) => setPayload({ ...payload, no_leverage: event.target.checked })} /> No leverage</label>
          <button className="primary-button" disabled={loading} type="submit">
            <PlayCircle size={16} />
            Run Validation
          </button>
        </form>
      </section>

      {loading && <LoadingState message="Running rolling out-of-sample validation and parameter sensitivity checks." />}

      {activeRun ? (
        <>
          <section className="metric-grid">
            <div className="metric-card"><FlaskConical size={20} /><span>Robustness score</span><strong>{activeRun.robustness_score.toFixed(1)}</strong></div>
            <div className="metric-card"><FlaskConical size={20} /><span>Status</span><strong className="compact-metric">{activeRun.strategy_status}</strong></div>
            <div className="metric-card"><FlaskConical size={20} /><span>Windows</span><strong>{activeRun.walk_forward_results.length}</strong></div>
            <div className="metric-card"><FlaskConical size={20} /><span>Parameter state</span><strong className="compact-metric">{String(activeRun.sensitivity_summary.message ?? "review")}</strong></div>
          </section>

          <section className="panel">
            <div className="section-heading">
              <h2>Walk-Forward Results</h2>
              <div className="row-actions">
                <span className="scanner-label swing-watchlist">{activeRun.strategy_status}</span>
                <button className="secondary-button" onClick={explainValidation} disabled={explaining} type="button">
                  <BrainCircuit size={16} />
                  Explain validation
                </button>
              </div>
            </div>
            <div className="validation-table">
              <div className="validation-row validation-head">
                <span>Train</span><span>Test</span><span>Return</span><span>Expectancy</span><span>Drawdown</span><span>Trades</span><span>Regime</span>
              </div>
              {activeRun.walk_forward_results.map((row, index) => (
                <div className="validation-row" key={`${row.test_period}-${index}`}>
                  <span data-label="Train">{row.train_period}</span>
                  <span data-label="Test">{row.test_period}</span>
                  <span data-label="Return">{num(row.test_metrics?.total_return).toFixed(2)}%</span>
                  <span data-label="Expectancy">{num(row.test_metrics?.expectancy).toFixed(2)}</span>
                  <span data-label="Drawdown">{num(row.test_metrics?.max_drawdown).toFixed(2)}%</span>
                  <span data-label="Trades">{num(row.test_metrics?.number_of_trades).toFixed(0)}</span>
                  <span data-label="Regime">{row.market_regime?.regime ?? "data unavailable"}</span>
                </div>
              ))}
            </div>
          </section>
          <AIExplanationCard explanation={explanation} />

          <section className="two-column">
            <div className="chart-panel">
              <h2>Parameter Sensitivity</h2>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={activeRun.parameter_sensitivity.map((row) => ({ ...row, label: `${row.parameter}: ${row.value}` }))}>
                  <CartesianGrid stroke="#1f2b36" vertical={false} />
                  <XAxis dataKey="label" minTickGap={16} stroke="#7b8794" />
                  <YAxis stroke="#7b8794" />
                  <Tooltip contentStyle={{ background: "#101820", border: "1px solid #27333f", borderRadius: 8, color: "#e6edf3" }} />
                  <Bar dataKey="total_return" fill="#46d39a" />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="panel">
              <div className="section-heading"><h2>Overfitting Warnings</h2></div>
              <div className="warning-card-grid single-column">
                {activeRun.overfitting_warnings.map((warning) => (
                  <div className="warning-card" key={warning}>
                    <AlertTriangle size={18} />
                    <div><strong>Validation warning</strong><p>{warning}</p></div>
                  </div>
                ))}
              </div>
            </div>
          </section>

          <section className="panel">
            <div className="section-heading"><h2>Regime Performance</h2></div>
            <div className="validation-table">
              <div className="validation-row regime-head">
                <span>Window</span><span>Regime</span><span>Volatility</span><span>Return</span><span>Expectancy</span><span>Drawdown</span>
              </div>
              {activeRun.regime_performance.map((row) => (
                <div className="validation-row regime-row" key={row.window}>
                  <span data-label="Window">{row.window}</span>
                  <span data-label="Regime">{row.regime}</span>
                  <span data-label="Volatility">{row.volatility_regime}</span>
                  <span data-label="Return">{num(row.total_return).toFixed(2)}%</span>
                  <span data-label="Expectancy">{num(row.expectancy).toFixed(2)}</span>
                  <span data-label="Drawdown">{num(row.max_drawdown).toFixed(2)}%</span>
                </div>
              ))}
            </div>
          </section>
        </>
      ) : null}

      <section className="panel">
        <div className="section-heading"><h2>Recent Validation Runs</h2></div>
        {runsLoading ? (
          <LoadingState message="Loading validation history." />
        ) : runs.length === 0 ? (
          <EmptyState title="No validation runs" message="Run a walk-forward validation to build strategy evidence." />
        ) : (
          <div className="comparison-table">
            <div className="comparison-row comparison-head"><span>ID</span><span>Strategy</span><span>Market</span><span>Score</span><span>Status</span><span>Created</span></div>
            {runs.map((run) => (
              <div className="comparison-row" key={run.id}>
                <span>#{run.id}</span><span>{run.strategy_name}</span><span>{run.market ?? "All"}</span><span>{run.robustness_score.toFixed(1)}</span><span>{run.strategy_status}</span><span>{new Date(run.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
