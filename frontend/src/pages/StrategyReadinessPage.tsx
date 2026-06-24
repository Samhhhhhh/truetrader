import { AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert, XCircle } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { api } from "../api/client";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { Market, StrategyReadiness } from "../types";

const strategies = [
  "Swing Breakout Watchlist",
  "Trend Pullback Watchlist",
  "Long-Term Quality Momentum Watchlist",
  "Oversold Bounce Watchlist"
];

function display(value: unknown) {
  if (value === null || value === undefined) return "N/A";
  if (typeof value === "number") return value.toFixed(value % 1 === 0 ? 0 : 2);
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export default function StrategyReadinessPage() {
  const [strategy, setStrategy] = useState(strategies[0]);
  const [market, setMarket] = useState<Market | "">("");
  const [readiness, setReadiness] = useState<StrategyReadiness | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setLoading(true);
      setReadiness(await api.getStrategyReadiness({ strategy_name: strategy, market }));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to check strategy readiness.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    load();
  }

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="warning-banner">
        <ShieldAlert size={20} />
        <div>
          <strong>Research readiness only</strong>
          <span>Never live trading. Never paper trading. Never broker execution. No guaranteed profit claims.</span>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Strict readiness checker</span>
            <h2>Strategy Research Suitability</h2>
          </div>
          {readiness && <span className="mode-pill">{readiness.readiness_level}</span>}
        </div>
        <form className="readiness-form" onSubmit={submit}>
          <select value={strategy} onChange={(event) => setStrategy(event.target.value)} aria-label="Strategy">
            {strategies.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <select value={market} onChange={(event) => setMarket(event.target.value as Market | "")} aria-label="Market">
            <option value="">India / US</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <button className="primary-button" disabled={loading} type="submit">
            <RefreshCw size={16} className={loading ? "spin" : ""} />
            Check Readiness
          </button>
        </form>
      </section>

      {loading && !readiness ? (
        <LoadingState message="Checking backtest, validation, risk, and data evidence." />
      ) : !readiness ? (
        <EmptyState title="No readiness result" message="Run the checker after refreshing data, backtests, and validation." />
      ) : (
        <>
          <section className="metric-grid">
            <div className="metric-card"><CheckCircle2 size={20} /><span>Passed checks</span><strong>{readiness.checklist.filter((item) => item.passed).length}</strong></div>
            <div className="metric-card"><XCircle size={20} /><span>Failed checks</span><strong>{readiness.checklist.filter((item) => !item.passed).length}</strong></div>
            <div className="metric-card"><AlertTriangle size={20} /><span>Failure reasons</span><strong>{readiness.failure_reasons.length}</strong></div>
            <div className="metric-card"><ShieldAlert size={20} /><span>Market</span><strong>{readiness.market ?? "All"}</strong></div>
          </section>

          <section className="panel">
            <div className="section-heading"><h2>Checklist</h2><span className="mode-pill">Strict criteria</span></div>
            <div className="readiness-checklist">
              {readiness.checklist.map((item) => (
                <div className={item.passed ? "checklist-row passed" : "checklist-row failed"} key={item.key}>
                  {item.passed ? <CheckCircle2 size={18} /> : <XCircle size={18} />}
                  <span>{item.label}</span>
                  <strong>{item.severity}</strong>
                </div>
              ))}
            </div>
          </section>

          <section className="two-column">
            <article className="panel">
              <div className="section-heading"><h2>Failure Reasons</h2></div>
              {readiness.failure_reasons.length ? (
                <div className="stacked-facts">{readiness.failure_reasons.map((item) => <span key={item}>{item}</span>)}</div>
              ) : (
                <div className="safe-strip"><CheckCircle2 size={18} /><span>No blocking failure reasons.</span></div>
              )}
            </article>
            <article className="panel">
              <div className="section-heading"><h2>Next Improvements</h2></div>
              {readiness.next_improvement_suggestions.length ? (
                <div className="stacked-facts">{readiness.next_improvement_suggestions.map((item) => <span key={item}>{item}</span>)}</div>
              ) : (
                <div className="safe-strip"><CheckCircle2 size={18} /><span>No immediate improvement suggestions from failed criteria.</span></div>
              )}
            </article>
          </section>

          <section className="panel">
            <div className="section-heading"><h2>Evidence Summary</h2><span className="mode-pill">{new Date(readiness.generated_at).toLocaleString()}</span></div>
            <div className="evidence-grid">
              {Object.entries(readiness.evidence_summary).map(([key, value]) => (
                <article className="evidence-card" key={key}>
                  <strong>{key.replace(/_/g, " ")}</strong>
                  <span>{display(value)}</span>
                </article>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
