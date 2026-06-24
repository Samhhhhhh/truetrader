import { AlertCircle, CheckCircle2, Shield } from "lucide-react";

import type { IdeaRead } from "../types";

interface IdeaCardProps {
  idea: IdeaRead;
}

export default function IdeaCard({ idea }: IdeaCardProps) {
  return (
    <article className="idea-card">
      <div className="idea-header">
        <div>
          <span className={`idea-type ${idea.idea_type}`}>{idea.idea_type}</span>
          <h3>
            {idea.symbol} <small>{idea.market}</small>
          </h3>
        </div>
        <div className="score-stack">
          <span>Setup {idea.setup_score.toFixed(1)}</span>
          <span>Risk {idea.risk_score.toFixed(1)}</span>
        </div>
      </div>

      <div className="zone-grid">
        <div>
          <span>Entry review</span>
          <strong>{idea.entry_zone}</strong>
        </div>
        <div>
          <span>Stop review</span>
          <strong>{idea.stop_loss_zone}</strong>
        </div>
        <div>
          <span>Target review</span>
          <strong>{idea.target_zone}</strong>
        </div>
        <div>
          <span>Risk/reward</span>
          <strong>{idea.risk_reward ? `${idea.risk_reward.toFixed(2)}x` : "N/A"}</strong>
        </div>
      </div>

      <div className="reason-grid">
        <div>
          <h4>
            <CheckCircle2 size={16} /> Bullish reasons
          </h4>
          <ul>
            {idea.bullish_reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
        <div>
          <h4>
            <AlertCircle size={16} /> Bearish risks
          </h4>
          <ul>
            {idea.bearish_risks.map((risk) => (
              <li key={risk}>{risk}</li>
            ))}
          </ul>
        </div>
      </div>

      <div className="invalidation">
        <Shield size={16} />
        <span>{idea.invalidation_condition}</span>
      </div>
      {idea.data_quality_warning && <p className="warning-copy">{idea.data_quality_warning}</p>}
      <p className="fine-print">{idea.not_financial_advice_disclaimer}</p>
    </article>
  );
}
