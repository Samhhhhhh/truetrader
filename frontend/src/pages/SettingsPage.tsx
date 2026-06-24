import { Database, KeyRound, ShieldCheck } from "lucide-react";

import { api } from "../api/client";

const restrictions = [
  "No live trading",
  "No paper trading",
  "No broker APIs",
  "No order execution",
  "No simulated order execution",
  "No F&O",
  "No leverage",
  "No intraday auto-trading",
  "No guaranteed profit claims"
];

export default function SettingsPage() {
  return (
    <div className="page-stack">
      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Local configuration</span>
            <h2>Data & AI Settings</h2>
          </div>
        </div>
        <div className="settings-grid">
          <div className="settings-row">
            <Database size={18} />
            <div>
              <strong>Backend API</strong>
              <span>{api.baseUrl}</span>
            </div>
          </div>
          <div className="settings-row">
            <KeyRound size={18} />
            <div>
              <strong>Provider mode</strong>
              <span>Yahoo Finance via yfinance works without paid API keys. FMP, Twelve Data, and Finnhub can be enabled with backend-only API keys.</span>
            </div>
          </div>
          <div className="settings-row">
            <ShieldCheck size={18} />
            <div>
              <strong>AI layer</strong>
              <span>Local rule-based explanations are active. OpenAI API integration is intentionally only a placeholder for later.</span>
            </div>
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Safety Restrictions</h2>
        </div>
        <div className="restriction-grid">
          {restrictions.map((restriction) => (
            <span key={restriction}>{restriction}</span>
          ))}
        </div>
      </section>
    </div>
  );
}
