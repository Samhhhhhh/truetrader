import {
  BarChart3,
  BookOpen,
  CandlestickChart,
  FlaskConical,
  GitCompare,
  LineChart,
  LayoutDashboard,
  ListChecks,
  NotebookPen,
  PanelRightOpen,
  PlugZap,
  Search,
  SearchCheck,
  Settings,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Target,
  SquareSigma,
  type LucideIcon
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { api } from "./api/client";
import ChartPage from "./pages/ChartPage";
import BacktestPage from "./pages/BacktestPage";
import DisclaimerPage from "./pages/DisclaimerPage";
import InvestingScreenerPage from "./pages/InvestingScreenerPage";
import MarketOverviewPage from "./pages/MarketOverviewPage";
import OpportunityRankingPage from "./pages/OpportunityRankingPage";
import ProviderStatusPage from "./pages/ProviderStatusPage";
import ReportsPage from "./pages/ReportsPage";
import ResearchPage from "./pages/ResearchPage";
import ResearchJournalPage from "./pages/ResearchJournalPage";
import RiskDashboardPage from "./pages/RiskDashboardPage";
import RiskSettingsPage from "./pages/RiskSettingsPage";
import StrategyScannerPage from "./pages/StrategyScannerPage";
import StrategyValidationPage from "./pages/StrategyValidationPage";
import SettingsPage from "./pages/SettingsPage";
import StrategyReadinessPage from "./pages/StrategyReadinessPage";
import TechnicalAnalysisPage from "./pages/TechnicalAnalysisPage";
import WatchlistPage from "./pages/WatchlistPage";

type PageKey =
  | "overview"
  | "watchlist"
  | "technical"
  | "investing"
  | "scanner"
  | "validation"
  | "readiness"
  | "opportunities"
  | "risk"
  | "riskSettings"
  | "backtest"
  | "chart"
  | "research"
  | "journal"
  | "reports"
  | "providers"
  | "settings"
  | "disclaimer";

const navItems: Array<{ key: PageKey; label: string; icon: LucideIcon }> = [
  { key: "overview", label: "Overview", icon: LayoutDashboard },
  { key: "watchlist", label: "Watchlist", icon: ListChecks },
  { key: "technical", label: "Technical", icon: LineChart },
  { key: "investing", label: "Investing", icon: SquareSigma },
  { key: "scanner", label: "Scanner", icon: SearchCheck },
  { key: "validation", label: "Validation", icon: FlaskConical },
  { key: "readiness", label: "Readiness", icon: Target },
  { key: "opportunities", label: "Opportunities", icon: GitCompare },
  { key: "risk", label: "Risk", icon: ShieldCheck },
  { key: "riskSettings", label: "Risk Settings", icon: SlidersHorizontal },
  { key: "backtest", label: "Backtests", icon: FlaskConical },
  { key: "chart", label: "Charts", icon: CandlestickChart },
  { key: "research", label: "Research", icon: BookOpen },
  { key: "journal", label: "Journal", icon: NotebookPen },
  { key: "reports", label: "Reports", icon: BarChart3 },
  { key: "providers", label: "Providers", icon: PlugZap },
  { key: "settings", label: "Settings", icon: Settings },
  { key: "disclaimer", label: "Disclaimer", icon: ShieldAlert }
];

function pageTitle(activePage: PageKey) {
  const item = navItems.find((navItem) => navItem.key === activePage);
  return item?.label ?? "Overview";
}

export default function App() {
  const [activePage, setActivePage] = useState<PageKey>("overview");
  const [symbolQuery, setSymbolQuery] = useState("");
  const [watchlistOpen, setWatchlistOpen] = useState(false);
  const [symbols, setSymbols] = useState<Array<{ symbol: string; market: string; name?: string | null }>>([]);

  useEffect(() => {
    let mounted = true;
    api.getDefaultWatchlist()
      .then((watchlist) => {
        if (mounted) setSymbols(watchlist.items.map((item) => item.symbol));
      })
      .catch(() => {
        if (mounted) setSymbols([]);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const matchingSymbols = useMemo(() => {
    const query = symbolQuery.trim().toUpperCase();
    if (!query) return symbols.slice(0, 6);
    return symbols.filter((item) => item.symbol.includes(query) || item.name?.toUpperCase().includes(query)).slice(0, 6);
  }, [symbolQuery, symbols]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-lockup">
          <div className="brand-mark">
            <BarChart3 size={24} />
          </div>
          <div>
            <strong>TrueTrader</strong>
            <span>Research OS</span>
          </div>
        </div>

        <nav className="nav-list" aria-label="Primary">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.key}
                className={activePage === item.key ? "nav-button active" : "nav-button"}
                onClick={() => setActivePage(item.key)}
                type="button"
                title={item.label}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="safety-rail">
          <strong>Manual research only</strong>
          <span>No broker APIs. No order placement. No paper trading.</span>
        </div>
      </aside>

      <main className="main-panel">
        <div className="market-status-bar">
          <span>Research only</span>
          <span>Manual review</span>
          <span>No live trading</span>
          <span>No paper trading</span>
          <span>No broker execution</span>
        </div>
        <header className="topbar">
          <div>
            <span className="eyebrow">Indian + US markets</span>
            <h1>{pageTitle(activePage)}</h1>
          </div>
          <div className="topbar-tools">
            <label className="command-palette">
              <Search size={16} />
              <input value={symbolQuery} onChange={(event) => setSymbolQuery(event.target.value)} placeholder="Search symbol" aria-label="Search symbol command palette" />
              {symbolQuery && (
                <div className="command-results">
                  {matchingSymbols.length ? matchingSymbols.map((item) => (
                    <button key={`${item.market}-${item.symbol}`} onClick={() => { setActivePage("chart"); setSymbolQuery(""); }} type="button">
                      <strong>{item.symbol}</strong>
                      <span>{item.market} / {item.name ?? "watchlist"}</span>
                    </button>
                  )) : <span>No watchlist match</span>}
                </div>
              )}
            </label>
            <button className="secondary-button" onClick={() => setWatchlistOpen(true)} type="button">
              <PanelRightOpen size={16} />
              Watchlist
            </button>
            <div className="mode-pill">AI explanations: local rules</div>
          </div>
        </header>

        {activePage === "overview" && <MarketOverviewPage />}
        {activePage === "watchlist" && <WatchlistPage />}
        {activePage === "technical" && <TechnicalAnalysisPage />}
        {activePage === "investing" && <InvestingScreenerPage />}
        {activePage === "scanner" && <StrategyScannerPage />}
        {activePage === "validation" && <StrategyValidationPage />}
        {activePage === "readiness" && <StrategyReadinessPage />}
        {activePage === "opportunities" && <OpportunityRankingPage />}
        {activePage === "risk" && <RiskDashboardPage />}
        {activePage === "riskSettings" && <RiskSettingsPage />}
        {activePage === "backtest" && <BacktestPage />}
        {activePage === "chart" && <ChartPage />}
        {activePage === "research" && <ResearchPage />}
        {activePage === "journal" && <ResearchJournalPage />}
        {activePage === "reports" && <ReportsPage />}
        {activePage === "providers" && <ProviderStatusPage />}
        {activePage === "settings" && <SettingsPage />}
        {activePage === "disclaimer" && <DisclaimerPage />}
      </main>

      {watchlistOpen && (
        <aside className="watchlist-drawer">
          <div className="section-heading">
            <div>
              <span className="eyebrow">Watchlist drawer</span>
              <h2>Manual Research</h2>
            </div>
            <button className="icon-button" onClick={() => setWatchlistOpen(false)} type="button">x</button>
          </div>
          <div className="compact-symbol-list">
            {symbols.map((item) => (
              <button className="compact-symbol-row drawer-row" key={`${item.market}-${item.symbol}`} onClick={() => { setActivePage("chart"); setWatchlistOpen(false); }} type="button">
                <div>
                  <strong>{item.symbol}</strong>
                  <small>{item.name ?? "data unavailable"}</small>
                </div>
                <span className="trend-pill sideways">{item.market}</span>
              </button>
            ))}
          </div>
        </aside>
      )}
    </div>
  );
}
