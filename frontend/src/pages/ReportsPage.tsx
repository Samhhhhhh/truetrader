import { Download, FileText, Printer, RefreshCw, ShieldAlert } from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { api } from "../api/client";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { Market, ReportData } from "../types";

const strategies = [
  "",
  "Swing Breakout Watchlist",
  "Trend Pullback Watchlist",
  "Long-Term Quality Momentum Watchlist",
  "Oversold Bounce Watchlist"
];

function numberValue(value: unknown) {
  return typeof value === "number" ? value : 0;
}

function metricLabel(key: string) {
  return key.replace(/_/g, " ");
}

export default function ReportsPage() {
  const [filters, setFilters] = useState({
    start_date: "",
    end_date: "",
    market: "" as Market | "",
    strategy: "",
    symbol: "",
    idea_type: ""
  });
  const [report, setReport] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const params = useMemo(() => ({
    start_date: filters.start_date || undefined,
    end_date: filters.end_date || undefined,
    market: filters.market || undefined,
    strategy: filters.strategy || undefined,
    symbol: filters.symbol.trim().toUpperCase() || undefined,
    idea_type: filters.idea_type || undefined
  }), [filters]);

  async function load() {
    try {
      setLoading(true);
      setReport(await api.getReports(params));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load reports.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  function applyFilters(event: FormEvent) {
    event.preventDefault();
    load();
  }

  const scoreDistribution = useMemo(() => {
    const tech = report?.reports?.technical_scanner_report?.score_distribution ?? {};
    return Object.entries(tech).map(([bucket, count]) => ({ bucket, count }));
  }, [report]);

  const backtestRows = useMemo(() => {
    return (report?.reports?.backtest_report ?? []).map((row: any) => ({
      id: `#${row.id}`,
      return_after_costs: numberValue(row.results?.return_after_costs),
      max_drawdown: numberValue(row.results?.max_drawdown),
      profit_factor: numberValue(row.results?.profit_factor)
    }));
  }, [report]);

  if (loading && !report) return <LoadingState message="Building reports and analytics." />;

  return (
    <div className="page-stack printable-report">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Reports and analytics</span>
            <h2>Research Performance Command Center</h2>
          </div>
          <div className="row-actions">
            <a className="secondary-button" href={api.getReportsExportUrl(params)}>
              <Download size={16} />
              Export CSV
            </a>
            <button className="secondary-button" onClick={() => window.print()} type="button">
              <Printer size={16} />
              Print HTML
            </button>
          </div>
        </div>
        <form className="report-filter-grid" onSubmit={applyFilters}>
          <input type="date" value={filters.start_date} onChange={(event) => setFilters({ ...filters, start_date: event.target.value })} aria-label="Start date" />
          <input type="date" value={filters.end_date} onChange={(event) => setFilters({ ...filters, end_date: event.target.value })} aria-label="End date" />
          <select value={filters.market} onChange={(event) => setFilters({ ...filters, market: event.target.value as Market | "" })} aria-label="Market">
            <option value="">India / US</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <select value={filters.strategy} onChange={(event) => setFilters({ ...filters, strategy: event.target.value })} aria-label="Strategy">
            {strategies.map((strategy) => <option key={strategy || "all"} value={strategy}>{strategy || "All strategies"}</option>)}
          </select>
          <input value={filters.symbol} onChange={(event) => setFilters({ ...filters, symbol: event.target.value })} placeholder="Symbol" aria-label="Symbol" />
          <input value={filters.idea_type} onChange={(event) => setFilters({ ...filters, idea_type: event.target.value })} placeholder="Idea type" aria-label="Idea type" />
          <button className="primary-button" disabled={loading} type="submit"><RefreshCw size={16} />Apply</button>
        </form>
      </section>

      {!report ? (
        <EmptyState title="No report" message="Refresh data or run analytics to populate reports." />
      ) : (
        <>
          <section className="metric-grid">
            <Metric title="Ideas generated" value={report.metrics.number_of_ideas_generated} />
            <Metric title="Ideas rejected" value={report.metrics.number_of_ideas_rejected} />
            <Metric title="Avg setup score" value={report.metrics.average_setup_score} />
            <Metric title="Avg risk score" value={report.metrics.average_risk_score} />
            <Metric title="Robustness" value={report.metrics.robustness_score} />
            <Metric title="Return after costs" value={report.metrics.backtest_return_after_costs} suffix="" />
            <Metric title="Max drawdown" value={report.metrics.max_drawdown} />
            <Metric title="Expectancy" value={report.metrics.expectancy} suffix="" />
          </section>

          <section className="two-column">
            <div className="chart-panel">
              <h2>Score Distribution</h2>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={scoreDistribution}>
                  <CartesianGrid stroke="#1f2b36" vertical={false} />
                  <XAxis dataKey="bucket" stroke="#7b8794" />
                  <YAxis stroke="#7b8794" />
                  <Tooltip contentStyle={{ background: "#101820", border: "1px solid #27333f", borderRadius: 8, color: "#e6edf3" }} />
                  <Bar dataKey="count" fill="#46d39a" />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="chart-panel">
              <h2>Backtests / Drawdowns</h2>
              <ResponsiveContainer width="100%" height={280}>
                <LineChart data={backtestRows}>
                  <CartesianGrid stroke="#1f2b36" vertical={false} />
                  <XAxis dataKey="id" stroke="#7b8794" />
                  <YAxis stroke="#7b8794" />
                  <Tooltip contentStyle={{ background: "#101820", border: "1px solid #27333f", borderRadius: 8, color: "#e6edf3" }} />
                  <Line dataKey="return_after_costs" stroke="#46d39a" strokeWidth={2} />
                  <Line dataKey="max_drawdown" stroke="#ff7b72" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="panel">
            <div className="section-heading"><h2>Reality Check</h2><span className="mode-pill">No hype machine</span></div>
            <div className="reality-grid">
              {report.reality_check.map((item) => (
                <article className="reality-card" key={item.question}>
                  <ShieldAlert size={18} />
                  <strong>{item.question}</strong>
                  <span>{item.answer}</span>
                  <p>{item.detail}</p>
                </article>
              ))}
            </div>
          </section>

          <section className="panel">
            <div className="section-heading"><h2>Report Metrics</h2><span className="mode-pill">{new Date(report.generated_at).toLocaleString()}</span></div>
            <div className="report-metric-table">
              {Object.entries(report.metrics).map(([key, value]) => (
                <div className="report-metric-row" key={key}>
                  <span>{metricLabel(key)}</span>
                  <strong>{typeof value === "object" && value !== null ? JSON.stringify(value) : String(value ?? "N/A")}</strong>
                </div>
              ))}
            </div>
          </section>

          <section className="panel">
            <div className="section-heading"><h2>Printable Summary</h2></div>
            <div className="warning-card-grid">
              {report.warnings.map((warning) => (
                <div className="warning-card" key={warning}>
                  <FileText size={18} />
                  <div><strong>Research warning</strong><p>{warning}</p></div>
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function Metric({ title, value, suffix = "" }: { title: string; value: unknown; suffix?: string }) {
  return (
    <div className="metric-card">
      <FileText size={20} />
      <span>{title}</span>
      <strong>{typeof value === "number" ? `${value.toFixed(value % 1 === 0 ? 0 : 2)}${suffix}` : String(value ?? "N/A")}</strong>
    </div>
  );
}
