export default function DisclaimerPage() {
  return (
    <div className="page-stack">
      <section className="panel prose-panel">
        <span className="eyebrow">Important</span>
        <h2>Research And Education Only</h2>
        <p>
          TrueTrader is an AI-assisted research and analysis platform for manual review. It is not financial advice,
          investment advice, a recommendation service, a trading bot, or a broker-connected product.
        </p>
        <p>
          Generated ideas are rule-based research prompts. Every entry zone, stop-loss zone, target zone, score, and
          risk/reward value is for manual analysis only and can be wrong because market data may be delayed, adjusted,
          incomplete, or stale.
        </p>
        <p>
          The platform has no live trading, no paper trading, no broker APIs, no order execution, no simulated order
          execution, no futures and options, no leverage, no intraday auto-trading, and no guaranteed profit claims.
        </p>
      </section>
    </div>
  );
}
