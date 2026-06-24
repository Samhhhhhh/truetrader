import { BrainCircuit, ShieldAlert } from "lucide-react";
import type { AIExplanation } from "../types";

export function AIExplanationCard({ explanation }: { explanation: AIExplanation | null }) {
  if (!explanation) return null;

  return (
    <section className="ai-card">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Strict AI research coach</span>
          <h2>{explanation.title}</h2>
        </div>
        <span className="mode-pill">{explanation.provider}</span>
      </div>
      <p className="body-copy">{explanation.summary}</p>
      <div className="reason-grid">
        <div>
          <h4><BrainCircuit size={16} /> Bullish case</h4>
          <ul>{explanation.bullish_case.map((item) => <li key={item}>{item}</li>)}</ul>
        </div>
        <div>
          <h4><ShieldAlert size={16} /> Bearish case</h4>
          <ul>{explanation.bearish_case.map((item) => <li key={item}>{item}</li>)}</ul>
        </div>
      </div>
      <div className="ai-warning-grid">
        <span><strong>Invalidation</strong>{explanation.invalidation_condition}</span>
        <span><strong>Missing data</strong>{explanation.missing_data_note}</span>
      </div>
      <div className="score-strip">
        {explanation.coach_actions.map((item) => <span key={item}>{item}</span>)}
      </div>
    </section>
  );
}
