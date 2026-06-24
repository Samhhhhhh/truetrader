import { useEffect, useState } from "react";

import { api } from "../api/client";
import IdeaCard from "../components/IdeaCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBlock";
import type { IdeaRead, ModuleStatus } from "../types";

export default function ResearchPage() {
  const [modules, setModules] = useState<ModuleStatus[]>([]);
  const [ideas, setIdeas] = useState<IdeaRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function loadResearch() {
      try {
        setLoading(true);
        const [moduleResponse, ideaResponse] = await Promise.all([api.getModules(), api.getIdeas()]);
        if (!mounted) return;
        setModules(moduleResponse);
        setIdeas(ideaResponse);
        setError(null);
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Unable to load research modules.");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    loadResearch();
    return () => {
      mounted = false;
    };
  }, []);

  if (loading) return <LoadingState message="Loading module status and review ideas." />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="page-stack">
      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Platform modules</span>
            <h2>Research Coverage</h2>
          </div>
        </div>
        <div className="module-grid">
          {modules.map((module) => (
            <article className="module-tile" key={module.key}>
              <span className={`status-dot ${module.status}`}>{module.status}</span>
              <h3>{module.label}</h3>
              <p>{module.description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <div>
            <span className="eyebrow">Scanner output</span>
            <h2>Manual-Review Ideas</h2>
          </div>
        </div>
        {ideas.length === 0 ? (
          <EmptyState title="No scanner output" message="Refresh stored market data to generate rule-based ideas." />
        ) : (
          <div className="idea-list">
            {ideas.map((idea) => (
              <IdeaCard idea={idea} key={`${idea.market}-${idea.symbol}`} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
