import { AlertTriangle, BrainCircuit, CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, Market, RiskDashboard, RiskReview } from "../types";

type MarketFilter = "ALL" | Market;

function summaryValue(value: unknown) {
  return typeof value === "number" ? value.toFixed(0) : "0";
}

function labelClass(label: string) {
  return `risk-label ${label}`;
}

function ReviewCard({ review, onExplain }: { review: RiskReview; onExplain: (review: RiskReview) => void }) {
  const approved = review.approved_for_watchlist;
  return (
    <article className={approved ? "risk-review-card approved" : "risk-review-card rejected"}>
      <div className="idea-header">
        <div>
          <span className={labelClass(review.final_risk_label)}>{review.final_risk_label}</span>
          <h3>{review.symbol ?? "Symbol"} <small>{review.market ?? ""}</small></h3>
        </div>
        {approved ? <CheckCircle2 size={22} /> : <ShieldAlert size={22} />}
      </div>
      <strong>{approved ? "Approved for watchlist review" : "NO CLEAR SETUP / AVOID"}</strong>
      {!approved && (
        <button className="secondary-button" onClick={() => onExplain(review)} type="button">
          <BrainCircuit size={16} />
          Why rejected
        </button>
      )}
      <div className="risk-factor-grid">
        <span>Risk {review.risk_score.toFixed(1)}</span>
        <span>Vol {review.volatility_risk.toFixed(1)}</span>
        <span>Liquidity {review.liquidity_risk.toFixed(1)}</span>
        <span>Trend {review.trend_risk.toFixed(1)}</span>
        <span>Event {review.event_risk.toFixed(1)}</span>
        <span>Data {review.data_quality_risk.toFixed(1)}</span>
      </div>
      <p className="body-copy">{review.explanation}</p>
      <div className="badge-row">
        {review.rejection_reasons.map((reason) => <span className="warning-badge" key={reason}>{reason}</span>)}
        {review.warnings.map((warning) => <span className="status-dot planned" key={warning}>{warning}</span>)}
      </div>
    </article>
  );
}

export default function RiskDashboardPage() {
  const [market, setMarket] = useState<MarketFilter>("ALL");
  const [dashboard, setDashboard] = useState<RiskDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [explanation, setExplanation] = useState<AIExplanation | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      try {
        setLoading(true);
        setDashboard(await api.getRiskDashboard(market === "ALL" ? undefined : market));
        setExplanation(null);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load risk dashboard.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, [market]);

  async function explainRejection(review: RiskReview) {
    try {
      setExplanation(await api.explain("stock_rejected", review as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to explain rejection.");
    }
  }

  if (loading) return <LoadingState message="Running strict risk review across stored symbols." />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Final authority</span>
            <h2>Risk Dashboard</h2>
          </div>
          <select value={market} onChange={(event) => setMarket(event.target.value as MarketFilter)} aria-label="Risk market filter">
            <option value="ALL">India / US</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
        </div>
        <div className="metric-grid">
          <div className="metric-card"><ShieldCheck size={20} /><span>Reviewed</span><strong>{summaryValue(dashboard?.summary.reviewed)}</strong></div>
          <div className="metric-card"><CheckCircle2 size={20} /><span>Approved</span><strong>{summaryValue(dashboard?.summary.approved)}</strong></div>
          <div className="metric-card"><ShieldAlert size={20} /><span>Rejected</span><strong>{summaryValue(dashboard?.summary.rejected)}</strong></div>
          <div className="metric-card"><AlertTriangle size={20} /><span>High / Avoid</span><strong>{summaryValue(dashboard?.summary.high_or_avoid)}</strong></div>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Idea approval / rejection display</span>
            <h2>Risk Reviews</h2>
          </div>
        </div>
        {!dashboard || dashboard.reviews.length === 0 ? (
          <EmptyState title="No reviews yet" message="Add and refresh symbols before risk analysis." />
        ) : (
          <div className="risk-review-grid">
            {dashboard.reviews.map((review) => <ReviewCard key={`${review.market}-${review.symbol}`} review={review} onExplain={explainRejection} />)}
          </div>
        )}
      </section>
      <AIExplanationCard explanation={explanation} />
    </div>
  );
}
