import { DatabaseZap, KeyRound, ShieldCheck, ShieldOff } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "../api/client";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { ProviderStatus } from "../types";

export default function ProviderStatusPage() {
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      try {
        setLoading(true);
        const response = await api.getProviderStatuses();
        if (mounted) setProviders(response);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load provider status.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, []);

  if (loading) return <LoadingState message="Checking backend provider configuration." />;

  return (
    <div className="page-stack">
      {error && <ErrorState message={error} />}

      <section className="warning-banner">
        <ShieldCheck size={20} />
        <div>
          <strong>Safe key handling</strong>
          <span>API keys are read only by the backend. No broker keys, trading APIs, or frontend key exposure.</span>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Provider status</span>
            <h2>Market Data and Research API Placeholders</h2>
          </div>
          <span className="mode-pill">yfinance default</span>
        </div>
        {providers.length === 0 ? (
          <EmptyState title="No providers" message="Provider registry did not return any configured entries." />
        ) : (
          <div className="provider-grid">
            {providers.map((provider) => (
              <article className={provider.enabled ? "provider-card enabled" : "provider-card disabled"} key={provider.name}>
                <div className="idea-header">
                  <div>
                    <span className={provider.enabled ? "status-dot active" : "status-dot planned"}>{provider.enabled ? "enabled" : "disabled"}</span>
                    <h3>{provider.label}</h3>
                    <small>{provider.name}</small>
                  </div>
                  {provider.enabled ? <DatabaseZap size={22} /> : <ShieldOff size={22} />}
                </div>
                <div className="risk-factor-grid">
                  <span>Key required: {provider.api_key_required ? "yes" : "no"}</span>
                  <span>Key detected: {provider.api_key_detected ? "yes" : "no"}</span>
                  <span>Default: {provider.default_provider ? "yes" : "no"}</span>
                  <span>Broker API: {provider.broker_api ? "yes" : "no"}</span>
                  <span>Trading API: {provider.trading_api ? "yes" : "no"}</span>
                  <span>Last fetch: {provider.last_successful_fetch ? new Date(provider.last_successful_fetch).toLocaleString() : "none"}</span>
                </div>
                {provider.error_status && (
                  <div className="risk-inline rejected">
                    <KeyRound size={16} />
                    <span>{provider.error_status}</span>
                  </div>
                )}
                <p className="body-copy">{provider.notes}</p>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
