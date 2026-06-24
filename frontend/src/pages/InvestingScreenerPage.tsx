import { AlertTriangle, BadgeCheck, BrainCircuit, Scale } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, DashboardOverview, DashboardRow, FundamentalAnalysis } from "../types";

function metricDisplay(group: Record<string, any>, key: string) {
  const value = group?.[key];
  return value?.display ?? "data unavailable";
}

export default function InvestingScreenerPage() {
  const [dashboard, setDashboard] = useState<DashboardOverview | null>(null);
  const [selected, setSelected] = useState<DashboardRow | null>(null);
  const [analysis, setAnalysis] = useState<FundamentalAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [explanation, setExplanation] = useState<AIExplanation | null>(null);
  const [explaining, setExplaining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      try {
        setLoading(true);
        const response = await api.getDashboardOverview();
        if (!mounted) return;
        setDashboard(response);
        setSelected(response.watchlist_rows[0] ?? null);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load investing screener.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (!selected) return;
    const selectedSymbol = selected.symbol;
    const selectedMarket = selected.market;
    let mounted = true;
    async function loadDetail() {
      try {
        setDetailLoading(true);
        const response = await api.getFundamentalAnalysis(selectedSymbol, selectedMarket);
        if (!mounted) return;
        setAnalysis(response);
        setExplanation(null);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load fundamental analysis.");
      } finally {
        if (mounted) setDetailLoading(false);
      }
    }
    loadDetail();
    return () => {
      mounted = false;
    };
  }, [selected]);

  async function explainFundamentals() {
    if (!analysis) return;
    try {
      setExplaining(true);
      setExplanation(await api.explain("fundamental_score", analysis as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to explain fundamentals.");
    } finally {
      setExplaining(false);
    }
  }

  const sortedRows = useMemo(
    () => [...(dashboard?.watchlist_rows ?? [])].sort((a, b) => b.fundamental_score - a.fundamental_score),
    [dashboard]
  );

  if (loading) return <LoadingState message="Loading investing scores and comparison table." />;
  if (error && !dashboard) return <ErrorState message={error} />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Investing screener</span>
            <h2>Fundamental Comparison</h2>
          </div>
          <div className="mode-pill">Research Only</div>
        </div>
        {sortedRows.length === 0 ? (
          <EmptyState title="No comparison data" message="Refresh watchlist fundamentals to populate investing scores." />
        ) : (
          <div className="comparison-table">
            <div className="comparison-row comparison-head">
              <span>Symbol</span>
              <span>Market</span>
              <span>Investing</span>
              <span>Technical</span>
              <span>Risk</span>
              <span>Status</span>
            </div>
            {sortedRows.map((row) => (
              <button className="comparison-row" key={`${row.market}-${row.symbol}`} onClick={() => setSelected(row)} type="button">
                <span>
                  <strong>{row.symbol}</strong>
                  <small>{row.name ?? "data unavailable"}</small>
                </span>
                <span>{row.market}</span>
                <span>{row.fundamental_score.toFixed(1)}</span>
                <span>{row.technical_score.toFixed(1)}</span>
                <span>{row.risk_score.toFixed(1)}</span>
                <span>{row.setup_status}</span>
              </button>
            ))}
          </div>
        )}
      </section>

      <section className="panel">
        {detailLoading || !analysis ? (
          <LoadingState message="Loading stock fundamental page." />
        ) : (
          <>
            <div className="section-heading">
              <div>
                <span className="eyebrow">{analysis.symbol}</span>
                <h2>{analysis.classification}</h2>
              </div>
              <div className="score-stack">
                <span>Investing {analysis.scores.final_investing_score.toFixed(1)}</span>
                <span>Risk {analysis.scores.risk_score.toFixed(1)}</span>
              </div>
            </div>
            <button className="secondary-button" onClick={explainFundamentals} disabled={explaining} type="button">
              <BrainCircuit size={16} />
              Explain fundamental score
            </button>

            <div className="score-explain-grid">
              <article>
                <BadgeCheck size={18} />
                <strong>Growth {analysis.scores.growth_score.toFixed(1)}</strong>
                <p>{analysis.growth.explanation}</p>
              </article>
              <article>
                <BadgeCheck size={18} />
                <strong>Quality {analysis.scores.quality_score.toFixed(1)}</strong>
                <p>{analysis.profitability.explanation}</p>
              </article>
              <article>
                <Scale size={18} />
                <strong>Valuation {analysis.scores.valuation_score.toFixed(1)}</strong>
                <p>{analysis.valuation.explanation}</p>
              </article>
              <article>
                <AlertTriangle size={18} />
                <strong>Momentum {analysis.scores.momentum_score.toFixed(1)}</strong>
                <p>{analysis.market_strength.explanation}</p>
              </article>
            </div>

            <div className="fundamental-grid">
              <div>
                <h3>Growth</h3>
                <span>Revenue: {metricDisplay(analysis.growth, "revenue_growth")}</span>
                <span>Profit: {metricDisplay(analysis.growth, "profit_growth")}</span>
                <span>EPS: {metricDisplay(analysis.growth, "eps_growth")}</span>
              </div>
              <div>
                <h3>Profitability</h3>
                <span>ROE: {metricDisplay(analysis.profitability, "roe")}</span>
                <span>ROCE: {metricDisplay(analysis.profitability, "roce")}</span>
                <span>Net margin: {metricDisplay(analysis.profitability, "net_margin")}</span>
                <span>Operating margin: {metricDisplay(analysis.profitability, "operating_margin")}</span>
              </div>
              <div>
                <h3>Balance Sheet</h3>
                <span>Debt/equity: {metricDisplay(analysis.balance_sheet, "debt_equity")}</span>
                <span>Cash/debt: {metricDisplay(analysis.balance_sheet, "cash_debt")}</span>
                <span>Interest coverage: {metricDisplay(analysis.balance_sheet, "interest_coverage")}</span>
              </div>
              <div>
                <h3>Valuation</h3>
                <span>PE: {metricDisplay(analysis.valuation, "pe")}</span>
                <span>Forward PE: {metricDisplay(analysis.valuation, "forward_pe")}</span>
                <span>Price/book: {metricDisplay(analysis.valuation, "price_book")}</span>
                <span>Price/sales: {metricDisplay(analysis.valuation, "price_sales")}</span>
              </div>
            </div>

            <div className="two-column">
              <article className="panel nested-panel">
                <h2>Red Flags</h2>
                {analysis.red_flags.length ? analysis.red_flags.map((flag) => <span className="warning-badge" key={flag}>{flag}</span>) : <span className="status-dot active">none detected from available data</span>}
              </article>
              <article className="panel nested-panel">
                <h2>Valuation Warnings</h2>
                {analysis.valuation_warnings.length ? analysis.valuation_warnings.map((flag) => <span className="warning-badge" key={flag}>{flag}</span>) : <span className="status-dot planned">valuation warning data unavailable or not triggered</span>}
              </article>
            </div>

            <p className="body-copy">{analysis.explanation}</p>
            <p className="fine-print">Missing data: {analysis.missing_data.length ? analysis.missing_data.join(", ") : "none reported"}</p>
            <AIExplanationCard explanation={explanation} />
          </>
        )}
      </section>
    </div>
  );
}
