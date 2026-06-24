import { BrainCircuit, Download, NotebookPen, RefreshCw } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { api } from "../api/client";
import { AIExplanationCard } from "../components/AIExplanationCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { AIExplanation, JournalEntry, JournalEntryCreate, JournalReview, Market } from "../types";

const today = new Date().toISOString().slice(0, 10);

const defaultEntry: JournalEntryCreate = {
  entry_date: today,
  symbol: "",
  market: "US",
  idea_type: "watchlist",
  strategy: "",
  setup_score: 50,
  risk_score: 50,
  technical_summary: "",
  fundamental_summary: "",
  reason_for_adding: "",
  reason_for_rejecting: "",
  entry_zone_considered: "",
  stop_loss_zone_considered: "",
  target_zone_considered: "",
  future_review_notes: "",
  mistake_category: "",
  emotion_category: "",
  user_notes: "",
  tags: [],
  screenshot_path: ""
};

export default function ResearchJournalPage() {
  const [entries, setEntries] = useState<JournalEntry[]>([]);
  const [weekly, setWeekly] = useState<JournalReview | null>(null);
  const [monthly, setMonthly] = useState<JournalReview | null>(null);
  const [form, setForm] = useState<JournalEntryCreate>(defaultEntry);
  const [tagsText, setTagsText] = useState("");
  const [symbolFilter, setSymbolFilter] = useState("");
  const [marketFilter, setMarketFilter] = useState<Market | "">("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [explanation, setExplanation] = useState<AIExplanation | null>(null);
  const [explaining, setExplaining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setLoading(true);
      const [entryResponse, weeklyResponse, monthlyResponse] = await Promise.all([
        api.listJournalEntries({ symbol: symbolFilter || undefined, market: marketFilter || undefined }),
        api.getJournalReview("weekly"),
        api.getJournalReview("monthly")
      ]);
      setEntries(entryResponse);
      setWeekly(weeklyResponse);
      setMonthly(monthlyResponse);
      setExplanation(null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load journal.");
    } finally {
      setLoading(false);
    }
  }

  async function reviewResearchNotes() {
    const context = weekly ?? monthly;
    if (!context) return;
    try {
      setExplaining(true);
      setExplanation(await api.explain("weekly_research_mistakes", context as unknown as Record<string, unknown>));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to review research notes.");
    } finally {
      setExplaining(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function createEntry(event: FormEvent) {
    event.preventDefault();
    try {
      setSaving(true);
      const payload = {
        ...form,
        symbol: form.symbol.trim().toUpperCase(),
        strategy: form.strategy?.trim() || undefined,
        tags: tagsText.split(",").map((tag) => tag.trim()).filter(Boolean)
      };
      await api.createJournalEntry(payload);
      setForm({ ...defaultEntry, entry_date: today });
      setTagsText("");
      await load();
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save journal note.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingState message="Loading research notes and review coach output." />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="metric-grid">
        <div className="metric-card"><NotebookPen size={20} /><span>Total notes</span><strong>{entries.length}</strong></div>
        <div className="metric-card"><NotebookPen size={20} /><span>Weekly notes</span><strong>{weekly?.entry_count ?? 0}</strong></div>
        <div className="metric-card"><NotebookPen size={20} /><span>Monthly notes</span><strong>{monthly?.entry_count ?? 0}</strong></div>
        <div className="metric-card"><NotebookPen size={20} /><span>Scope</span><strong className="compact-metric">Research notes only</strong></div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Decision journal</span>
            <h2>Add Research Note</h2>
          </div>
          <a className="secondary-button" href={api.getJournalExportUrl()}>
            <Download size={16} />
            Export CSV
          </a>
          <button className="secondary-button" onClick={reviewResearchNotes} disabled={explaining} type="button">
            <BrainCircuit size={16} />
            Review my research notes
          </button>
        </div>
        <form className="journal-form" onSubmit={createEntry}>
          <input type="date" value={form.entry_date} onChange={(event) => setForm({ ...form, entry_date: event.target.value })} aria-label="Date" />
          <input required value={form.symbol} onChange={(event) => setForm({ ...form, symbol: event.target.value })} placeholder="Symbol" aria-label="Symbol" />
          <select value={form.market} onChange={(event) => setForm({ ...form, market: event.target.value as Market })} aria-label="Market">
            <option value="US">US</option>
            <option value="IN">India</option>
          </select>
          <select value={form.idea_type} onChange={(event) => setForm({ ...form, idea_type: event.target.value as JournalEntryCreate["idea_type"] })} aria-label="Idea type">
            <option value="watchlist">watchlist</option>
            <option value="investing">investing</option>
            <option value="swing">swing</option>
            <option value="avoid">avoid</option>
            <option value="rejected">rejected</option>
          </select>
          <input value={form.strategy} onChange={(event) => setForm({ ...form, strategy: event.target.value })} placeholder="Strategy" aria-label="Strategy" />
          <input type="number" value={form.setup_score ?? ""} onChange={(event) => setForm({ ...form, setup_score: Number(event.target.value) })} placeholder="Setup score" aria-label="Setup score" />
          <input type="number" value={form.risk_score ?? ""} onChange={(event) => setForm({ ...form, risk_score: Number(event.target.value) })} placeholder="Risk score" aria-label="Risk score" />
          <input value={form.mistake_category} onChange={(event) => setForm({ ...form, mistake_category: event.target.value })} placeholder="Mistake category" aria-label="Mistake category" />
          <input value={form.emotion_category} onChange={(event) => setForm({ ...form, emotion_category: event.target.value })} placeholder="Emotion category" aria-label="Emotion category" />
          <input value={tagsText} onChange={(event) => setTagsText(event.target.value)} placeholder="Tags: valuation, pullback" aria-label="Tags" />
          <textarea value={form.technical_summary} onChange={(event) => setForm({ ...form, technical_summary: event.target.value })} placeholder="Technical summary" aria-label="Technical summary" />
          <textarea value={form.fundamental_summary} onChange={(event) => setForm({ ...form, fundamental_summary: event.target.value })} placeholder="Fundamental summary" aria-label="Fundamental summary" />
          <textarea value={form.reason_for_adding} onChange={(event) => setForm({ ...form, reason_for_adding: event.target.value })} placeholder="Reason for adding to watchlist" aria-label="Reason for adding" />
          <textarea value={form.reason_for_rejecting} onChange={(event) => setForm({ ...form, reason_for_rejecting: event.target.value })} placeholder="Reason for rejecting" aria-label="Reason for rejecting" />
          <input value={form.entry_zone_considered} onChange={(event) => setForm({ ...form, entry_zone_considered: event.target.value })} placeholder="Entry zone considered" aria-label="Entry zone considered" />
          <input value={form.stop_loss_zone_considered} onChange={(event) => setForm({ ...form, stop_loss_zone_considered: event.target.value })} placeholder="Stop-loss zone considered" aria-label="Stop-loss zone considered" />
          <input value={form.target_zone_considered} onChange={(event) => setForm({ ...form, target_zone_considered: event.target.value })} placeholder="Target zone considered" aria-label="Target zone considered" />
          <textarea value={form.future_review_notes} onChange={(event) => setForm({ ...form, future_review_notes: event.target.value })} placeholder="Future review notes" aria-label="Future review notes" />
          <textarea value={form.user_notes} onChange={(event) => setForm({ ...form, user_notes: event.target.value })} placeholder="User notes" aria-label="User notes" />
          <input value={form.screenshot_path} onChange={(event) => setForm({ ...form, screenshot_path: event.target.value })} placeholder="Optional screenshot path" aria-label="Screenshot path" />
          <button className="primary-button" disabled={saving} type="submit">
            <NotebookPen size={16} />
            Save Note
          </button>
        </form>
      </section>

      <section className="two-column">
        <ReviewPanel title="Weekly Review" review={weekly} />
        <ReviewPanel title="Monthly Review" review={monthly} />
      </section>
      <AIExplanationCard explanation={explanation} />

      <section className="panel">
        <div className="section-heading">
          <div><span className="eyebrow">Symbol-linked notes</span><h2>Research Notes</h2></div>
          <div className="row-actions">
            <input value={symbolFilter} onChange={(event) => setSymbolFilter(event.target.value)} placeholder="Symbol filter" aria-label="Symbol filter" />
            <select value={marketFilter} onChange={(event) => setMarketFilter(event.target.value as Market | "")} aria-label="Market filter">
              <option value="">All</option>
              <option value="US">US</option>
              <option value="IN">India</option>
            </select>
            <button className="secondary-button" type="button" onClick={load}><RefreshCw size={16} />Refresh</button>
          </div>
        </div>
        {entries.length === 0 ? (
          <EmptyState title="No research notes" message="Add the first watchlist decision note to start review." />
        ) : (
          <div className="journal-list">
            {entries.map((entry) => (
              <article className="journal-card" key={entry.id}>
                <div className="idea-header">
                  <div>
                    <span className={`idea-type ${entry.idea_type === "rejected" ? "avoid" : entry.idea_type}`}>{entry.idea_type}</span>
                    <h3>{entry.symbol}</h3>
                    <small>{entry.market} / {entry.strategy || "No strategy"}</small>
                  </div>
                  <div className="score-stack">
                    <span>Setup {entry.setup_score ?? "NA"}</span>
                    <span>Risk {entry.risk_score ?? "NA"}</span>
                  </div>
                </div>
                <p className="body-copy">{entry.user_notes || entry.reason_for_adding || entry.reason_for_rejecting || "No note text yet."}</p>
                <div className="score-strip">
                  <span>{entry.date}</span>
                  {(entry.tags ?? []).map((tag) => <span key={tag}>{tag}</span>)}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function ReviewPanel({ title, review }: { title: string; review: JournalReview | null }) {
  if (!review) return <LoadingState message={`Loading ${title.toLowerCase()}.`} />;
  return (
    <section className="panel">
      <div className="section-heading"><h2>{title}</h2><span className="mode-pill">{review.entry_count} notes</span></div>
      <div className="stacked-facts">
        {review.coach_observations.map((item) => <span key={item}>{item}</span>)}
      </div>
      <div className="risk-factor-grid">
        {Object.entries(review.mistake_breakdown).map(([label, value]) => <span key={label}>Mistake: {label} ({value})</span>)}
        {Object.entries(review.emotion_breakdown).map(([label, value]) => <span key={label}>Emotion: {label} ({value})</span>)}
      </div>
      <div className="comparison-table compact-review-table">
        {review.strategy_review.map((row) => (
          <div className="comparison-row" key={row.strategy}>
            <span>{row.strategy}</span><span>{row.notes} notes</span><span>{row.average_later_price_move_pct ?? "NA"}%</span><span>{row.review}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
