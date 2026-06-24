import { BrainCircuit, Download, Filter, SearchCheck, ShieldAlert } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, Market, StrategyIdea } from "../types";

const strategies = [
  "All strategies",
  "Swing Breakout Watchlist",
  "Trend Pullback Watchlist",
  "Long-Term Quality Momentum Watchlist",
  "Oversold Bounce Watchlist"
];

type MarketFilter = "ALL" | Market;
type ScoreFilter = "all" | "high" | "low";
type RiskFilter = "all" | "high" | "low";
type TrendFilter = "all" | "bullish" | "bearish" | "sideways";
type VolumeFilter = "all" | "high" | "normal";

function csvEscape(value: unknown) {
  const text = String(value ?? "");
  return `"${text.replace(/"/g, '""')}"`;
}

export default function StrategyScannerPage() {
  const [ideas, setIdeas] = useState<StrategyIdea[]>([]);
  const [market, setMarket] = useState<MarketFilter>("ALL");
  const [strategy, setStrategy] = useState("All strategies");
  const [score, setScore] = useState<ScoreFilter>("all");
  const [risk, setRisk] = useState<RiskFilter>("all");
  const [trend, setTrend] = useState<TrendFilter>("all");
  const [volume, setVolume] = useState<VolumeFilter>("all");
  const [loading, setLoading] = useState(true);
  const [explanation, setExplanation] = useState<AIExplanation | null>(null);
  const [explainingKey, setExplainingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      try {
        setLoading(true);
        const response = await api.getScannerIdeas({
          market: market === "ALL" ? undefined : market,
          strategy: strategy === "All strategies" ? undefined : strategy
        });
        if (!mounted) return;
        setIdeas(response);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load scanner.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, [market, strategy]);

  const filtered = useMemo(() => {
    return ideas
      .filter((idea) => {
        if (score === "high" && idea.setup_score < 65) return false;
        if (score === "low" && idea.setup_score >= 40) return false;
        if (risk === "high" && !["high risk", "avoid"].includes(idea.risk_label)) return false;
        if (risk === "low" && ["high risk", "avoid"].includes(idea.risk_label)) return false;
        if (trend !== "all" && idea.trend !== trend) return false;
        if (volume === "high" && idea.volume_label !== "high relative volume") return false;
        if (volume === "normal" && idea.volume_label === "high relative volume") return false;
        return true;
      })
      .sort((a, b) => b.setup_score - a.setup_score);
  }, [ideas, risk, score, trend, volume]);

  function exportCsv() {
    const header = [
      "symbol",
      "market",
      "strategy",
      "category",
      "setup_score",
      "confidence_score",
      "risk_label",
      "entry_zone",
      "stop_loss_zone",
      "target_1",
      "target_2",
      "risk_reward",
      "invalidation"
    ];
    const rows = filtered.map((idea) => [
      idea.symbol,
      idea.market,
      idea.strategy_name,
      idea.final_category,
      idea.setup_score,
      idea.confidence_score,
      idea.risk_label,
      idea.entry_zone,
      idea.stop_loss_zone,
      idea.target_1,
      idea.target_2,
      idea.risk_reward ?? "",
      idea.invalidation_condition
    ]);
    const csv = [header, ...rows].map((row) => row.map(csvEscape).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "truetrader-scanner-results.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  async function explainIdea(idea: StrategyIdea, rejected: boolean) {
    const key = `${idea.symbol}-${idea.strategy_name}`;
    try {
      setExplainingKey(key);
      setExplanation(await api.explain(rejected ? "stock_rejected" : "technical_setup", idea as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to explain scanner idea.");
    } finally {
      setExplainingKey(null);
    }
  }

  if (loading) return <LoadingState message="Scanning watchlist strategies for manual-review ideas." />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Strategy scanner</span>
            <h2>Manual-Review Stock Ideas</h2>
          </div>
          <button className="secondary-button" onClick={exportCsv} type="button">
            <Download size={16} />
            Export CSV
          </button>
        </div>
        <div className="filter-grid scanner-filters">
          <select value={market} onChange={(event) => setMarket(event.target.value as MarketFilter)} aria-label="Market">
            <option value="ALL">India / US</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <select value={strategy} onChange={(event) => setStrategy(event.target.value)} aria-label="Strategy">
            {strategies.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <select value={score} onChange={(event) => setScore(event.target.value as ScoreFilter)} aria-label="Score">
            <option value="all">Score</option>
            <option value="high">High score</option>
            <option value="low">Low score</option>
          </select>
          <select value={risk} onChange={(event) => setRisk(event.target.value as RiskFilter)} aria-label="Risk">
            <option value="all">Risk</option>
            <option value="high">High risk</option>
            <option value="low">Low risk</option>
          </select>
          <select value={trend} onChange={(event) => setTrend(event.target.value as TrendFilter)} aria-label="Trend">
            <option value="all">Trend</option>
            <option value="bullish">Bullish</option>
            <option value="bearish">Bearish</option>
            <option value="sideways">Sideways</option>
          </select>
          <select value={volume} onChange={(event) => setVolume(event.target.value as VolumeFilter)} aria-label="Volume">
            <option value="all">Volume</option>
            <option value="high">High relative volume</option>
            <option value="normal">Normal volume</option>
          </select>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Sorted by setup score</span>
            <h2>{filtered.length} Research Ideas</h2>
          </div>
          <div className="mode-pill">
            <Filter size={14} />
            Research Only
          </div>
        </div>
        {filtered.length === 0 ? (
          <EmptyState title="No scanner matches" message="No strategy currently passes the selected filters." />
        ) : (
          <div className="scanner-grid">
            {filtered.map((idea) => (
              <article className="scanner-card" key={`${idea.symbol}-${idea.strategy_name}-${idea.final_category}`}>
                <div className="idea-header">
                  <div>
                    <span className={`scanner-label ${idea.final_category.replace(/\s+/g, "-")}`}>{labelFor(idea.final_category)}</span>
                    <h3>{idea.symbol} <small>{idea.market}</small></h3>
                  </div>
                  <SearchCheck size={22} />
                </div>
                <strong>{idea.strategy_name}</strong>
                <div className="row-actions">
                  <button className="secondary-button" onClick={() => explainIdea(idea, false)} disabled={explainingKey === `${idea.symbol}-${idea.strategy_name}`} type="button">
                    <BrainCircuit size={16} />
                    Explain this setup
                  </button>
                  {(idea.final_category === "avoid" || idea.final_category === "no clear setup") && (
                    <button className="secondary-button" onClick={() => explainIdea(idea, true)} disabled={explainingKey === `${idea.symbol}-${idea.strategy_name}`} type="button">
                      <ShieldAlert size={16} />
                      Why rejected
                    </button>
                  )}
                </div>
                {idea.risk_review && (
                  <div className={idea.risk_review.approved_for_watchlist ? "risk-inline approved" : "risk-inline rejected"}>
                    <strong>{idea.risk_review.approved_for_watchlist ? "Risk Approved" : "NO CLEAR SETUP / AVOID"}</strong>
                    <span>{idea.risk_review.explanation}</span>
                  </div>
                )}
                <div className="zone-grid compact-zones">
                  <div><span>Entry review</span><strong>{idea.entry_zone}</strong></div>
                  <div><span>Stop review</span><strong>{idea.stop_loss_zone}</strong></div>
                  <div><span>Target 1</span><strong>{idea.target_1}</strong></div>
                  <div><span>Target 2</span><strong>{idea.target_2}</strong></div>
                </div>
                <div className="score-strip">
                  <span>Setup {idea.setup_score.toFixed(1)}</span>
                  <span>Confidence {idea.confidence_score.toFixed(1)}</span>
                  <span>RR {idea.risk_reward ? idea.risk_reward.toFixed(2) : "N/A"}</span>
                  <span>{idea.risk_label}</span>
                </div>
                <div className="reason-grid">
                  <div>
                    <h4>Bullish reasons</h4>
                    <ul>{idea.bullish_reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
                  </div>
                  <div>
                    <h4>Bearish risks</h4>
                    <ul>{idea.bearish_risks.map((item) => <li key={item}>{item}</li>)}</ul>
                  </div>
                </div>
                <p className="fine-print">{idea.invalidation_condition}</p>
              </article>
            ))}
          </div>
        )}
      </section>
      <AIExplanationCard explanation={explanation} />
    </div>
  );
}

function labelFor(category: string) {
  if (category === "investing watchlist" || category === "swing watchlist") return "WATCHLIST IDEA";
  if (category === "high risk") return "HIGH RISK";
  if (category === "avoid") return "AVOID";
  return "NO CLEAR SETUP";
}
