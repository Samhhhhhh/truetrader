import { ShieldCheck, SlidersHorizontal } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "../api/client";
import { ErrorState, LoadingState } from "../components/StateBlock";

export default function RiskSettingsPage() {
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      try {
        setLoading(true);
        setSettings(await api.getRiskSettings());
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load risk settings.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, []);

  if (loading) return <LoadingState message="Loading strict risk settings." />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Risk settings page</span>
            <h2>Strict Watchlist Gate</h2>
          </div>
          <div className="mode-pill"><ShieldCheck size={14} /> Final authority</div>
        </div>
        <div className="settings-grid strict-settings-grid">
          {Object.entries(settings ?? {}).map(([key, value]) => (
            <div className="settings-row" key={key}>
              <SlidersHorizontal size={18} />
              <div>
                <strong>{key.replace(/_/g, " ")}</strong>
                <span>{String(value)}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="panel prose-panel">
        <h2>Risk Policy</h2>
        <p>
          No idea can appear as a serious watchlist opportunity without a stop-loss zone, clear invalidation,
          sufficient data, acceptable liquidity, and risk/reward of at least 1.5. Risk/reward above 2.0 is preferred.
        </p>
        <p>
          The scanner may like a setup, but the risk engine has final authority. Rejected ideas are shown as
          NO CLEAR SETUP / AVOID for research only.
        </p>
      </section>
    </div>
  );
}
