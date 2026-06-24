import { GitCompare, ListFilter, ShieldAlert } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { api } from "../api/client";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { Market, OpportunityRanking, OpportunityRankingResponse } from "../types";

type SortKey = "final_opportunity_score" | "technical_score" | "fundamental_score" | "risk_score" | "strategy_score";

export default function OpportunityRankingPage() {
  const [data, setData] = useState<OpportunityRankingResponse | null>(null);
  const [market, setMarket] = useState<Market | "">("");
  const [category, setCategory] = useState("");
  const [risk, setRisk] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("final_opportunity_score");
  const [selected, setSelected] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function loadRankings() {
      try {
        setLoading(true);
        const response = await api.getOpportunityRankings(market || undefined);
        if (!mounted) return;
        setData(response);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load opportunity rankings.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    loadRankings();
    return () => {
      mounted = false;
    };
  }, [market]);

  const rows = useMemo(() => {
    const source = data?.rankings ?? [];
    return [...source]
      .filter((row) => !category || row.ranking_category === category)
      .filter((row) => !risk || row.risk_label === risk)
      .sort((a, b) => {
        if (sortKey === "risk_score") return a[sortKey] - b[sortKey];
        return b[sortKey] - a[sortKey];
      });
  }, [data, category, risk, sortKey]);

  const selectedRows = rows.filter((row) => selected.includes(`${row.market}-${row.symbol}`));

  function toggle(row: OpportunityRanking) {
    const key = `${row.market}-${row.symbol}`;
    setSelected((current) => current.includes(key) ? current.filter((item) => item !== key) : [...current, key].slice(-4));
  }

  if (loading) return <LoadingState message="Ranking opportunities with technical, fundamental, strategy, validation, and risk context." />;
  if (error) return <ErrorState message={error} />;
  if (!data) return <EmptyState title="No rankings" message="No ranking data was returned." />;

  const categories = Array.from(new Set(data.rankings.map((row) => row.ranking_category)));
  const risks = Array.from(new Set(data.rankings.map((row) => row.risk_label)));

  return (
    <div className="page-stack">
      <section className="metric-grid">
        <div className="metric-card"><ListFilter size={20} /><span>Ranked symbols</span><strong>{data.rankings.length}</strong></div>
        <div className="metric-card"><ListFilter size={20} /><span>Top ideas</span><strong>{data.top_10_ideas.length}</strong></div>
        <div className="metric-card"><ShieldAlert size={20} /><span>Rejected</span><strong>{data.rejected_ideas.length}</strong></div>
        <div className="metric-card"><GitCompare size={20} /><span>Validation context</span><strong className="compact-metric">{String(data.validation_context.message ?? "No validation")}</strong></div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Quality of opportunity</span>
            <h2>Opportunity Ranking</h2>
          </div>
          <div className="mode-pill">Risk gate has final authority</div>
        </div>
        <div className="filter-grid opportunity-filters">
          <select value={market} onChange={(event) => setMarket(event.target.value as Market | "")} aria-label="Market filter">
            <option value="">All markets</option>
            <option value="IN">India</option>
            <option value="US">US</option>
          </select>
          <select value={category} onChange={(event) => setCategory(event.target.value)} aria-label="Category filter">
            <option value="">All categories</option>
            {categories.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <select value={risk} onChange={(event) => setRisk(event.target.value)} aria-label="Risk filter">
            <option value="">All risk labels</option>
            {risks.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <select value={sortKey} onChange={(event) => setSortKey(event.target.value as SortKey)} aria-label="Sort">
            <option value="final_opportunity_score">Final score</option>
            <option value="technical_score">Technical score</option>
            <option value="fundamental_score">Fundamental score</option>
            <option value="risk_score">Lowest risk</option>
            <option value="strategy_score">Strategy score</option>
          </select>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading"><h2>Sortable Ranking Table</h2></div>
        {rows.length === 0 ? (
          <EmptyState title="No matching rankings" message="Adjust filters to see more symbols." />
        ) : (
          <div className="opportunity-table">
            <div className="opportunity-row opportunity-head">
              <span>Compare</span><span>Symbol</span><span>Category</span><span>Final</span><span>Tech</span><span>Fund</span><span>Risk</span><span>Strategy</span><span>Status</span>
            </div>
            {rows.map((row) => (
              <div className="opportunity-row" key={`${row.market}-${row.symbol}`}>
                <span data-label="Compare"><input type="checkbox" checked={selected.includes(`${row.market}-${row.symbol}`)} onChange={() => toggle(row)} aria-label={`Compare ${row.symbol}`} /></span>
                <span data-label="Symbol"><strong>{row.symbol}</strong><small>{row.name ?? row.market}</small></span>
                <span data-label="Category"><span className={`scanner-label ${row.ranking_category.replace(/\s+/g, "-")}`}>{row.ranking_category}</span></span>
                <span data-label="Final">{row.final_opportunity_score.toFixed(1)}</span>
                <span data-label="Tech">{row.technical_score.toFixed(1)}</span>
                <span data-label="Fund">{row.fundamental_score.toFixed(1)}</span>
                <span data-label="Risk">{row.risk_score.toFixed(1)}</span>
                <span data-label="Strategy">{row.strategy_score.toFixed(1)}</span>
                <span data-label="Status">{row.approved_for_watchlist ? "Manual Review" : "NO CLEAR SETUP / AVOID"}</span>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="two-column">
        <div className="panel">
          <div className="section-heading"><h2>Top 10 Ideas</h2></div>
          {data.top_10_ideas.length === 0 ? (
            <EmptyState title="No approved ideas" message="The risk engine did not approve any serious watchlist opportunities." />
          ) : (
            <div className="compact-symbol-list">
              {data.top_10_ideas.map((row) => (
                <div className="compact-symbol-row" key={`${row.market}-${row.symbol}`}>
                  <div><strong>{row.symbol}</strong><small>{row.explanation}</small></div>
                  <span className="positive">{row.final_opportunity_score.toFixed(1)}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="panel">
          <div className="section-heading"><h2>Compare Stocks</h2></div>
          {selectedRows.length === 0 ? (
            <EmptyState title="Nothing selected" message="Select up to four rows from the ranking table." />
          ) : (
            <div className="score-explain-grid compare-grid">
              {selectedRows.map((row) => (
                <article key={`${row.market}-${row.symbol}`}>
                  <strong>{row.symbol}</strong>
                  <p>{row.explanation}</p>
                  <div className="score-strip">
                    <span>Final {row.final_opportunity_score.toFixed(1)}</span>
                    <span>Risk {row.risk_score.toFixed(1)}</span>
                    <span>{row.strategy_name}</span>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="panel">
        <div className="section-heading"><h2>Rejected Ideas</h2><span className="scanner-label avoid">NO CLEAR SETUP / AVOID</span></div>
        {data.rejected_ideas.length === 0 ? (
          <EmptyState title="No rejected ideas" message="No rejected ranking rows are currently available." />
        ) : (
          <div className="idea-list compact">
            {data.rejected_ideas.slice(0, 9).map((row) => (
              <article className="idea-card" key={`${row.market}-${row.symbol}`}>
                <span className="scanner-label avoid">{row.ranking_category}</span>
                <h3>{row.symbol}</h3>
                <p className="body-copy">{row.explanation}</p>
                <ul>
                  {(row.rejection_reasons ?? row.low_reasons).slice(0, 4).map((reason) => <li key={reason}>{reason}</li>)}
                </ul>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
