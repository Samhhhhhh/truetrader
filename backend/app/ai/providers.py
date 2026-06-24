from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.core.config import get_settings


AI_TASKS = {
    "technical_setup",
    "fundamental_score",
    "watchlist_reason",
    "stock_rejected",
    "risk_reward",
    "backtest_result",
    "walk_forward_validation",
    "overfitting_warning",
    "no_clear_setup",
    "weekly_research_mistakes",
}

TASK_TITLES = {
    "technical_setup": "Technical Setup Coach",
    "fundamental_score": "Fundamental Score Coach",
    "watchlist_reason": "Why This Is On Watchlist",
    "stock_rejected": "Why This Was Rejected",
    "risk_reward": "Risk / Reward Coach",
    "backtest_result": "Backtest Result Coach",
    "walk_forward_validation": "Walk-Forward Validation Coach",
    "overfitting_warning": "Overfitting Warning Coach",
    "no_clear_setup": "No Clear Setup Coach",
    "weekly_research_mistakes": "Research Mistake Review",
}

SAFETY_RULES = [
    "No guaranteed profit claims.",
    "No sure-shot language.",
    "Never hide risk.",
    "Prefer watchlist and manual review language over buy-now language.",
    "Explain both bullish and bearish case.",
    "Mention invalidation and missing or incomplete data.",
    "Clearly say when no good setup exists.",
]


class AIProvider(ABC):
    name = "base"

    @abstractmethod
    def explain(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def _normalized_task(self, task: str) -> str:
        if task not in AI_TASKS:
            return "technical_setup"
        return task

    def _safe_text(self, text: str) -> str:
        replacements = {
            "guaranteed profit": "uncertain outcome",
            "guaranteed": "not guaranteed",
            "sure shot": "manual-review watchlist idea",
            "sure-shot": "manual-review watchlist idea",
            "buy now": "review for watchlist",
            "buy": "watchlist review",
        }
        safe = text
        for source, target in replacements.items():
            safe = safe.replace(source, target).replace(source.title(), target)
        return safe

    def _finalize(self, task: str, payload: dict[str, Any]) -> dict[str, Any]:
        payload["task"] = self._normalized_task(task)
        payload["title"] = payload.get("title") or TASK_TITLES[payload["task"]]
        payload["provider"] = self.name
        payload["safety_rules"] = SAFETY_RULES
        for key, value in list(payload.items()):
            if isinstance(value, str):
                payload[key] = self._safe_text(value)
            elif isinstance(value, list):
                payload[key] = [self._safe_text(str(item)) for item in value]
        return payload


class LocalRuleBasedAIProvider(AIProvider):
    name = "local-rule-based"

    def explain(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        task = self._normalized_task(task)
        handlers = {
            "technical_setup": self._technical_setup,
            "fundamental_score": self._fundamental_score,
            "watchlist_reason": self._watchlist_reason,
            "stock_rejected": self._stock_rejected,
            "risk_reward": self._risk_reward,
            "backtest_result": self._backtest_result,
            "walk_forward_validation": self._walk_forward_validation,
            "overfitting_warning": self._overfitting_warning,
            "no_clear_setup": self._no_clear_setup,
            "weekly_research_mistakes": self._weekly_research_mistakes,
        }
        return self._finalize(task, handlers[task](context))

    def _symbol(self, context: dict[str, Any]) -> str:
        return str(context.get("symbol") or context.get("ticker") or "This stock")

    def _missing_data_note(self, context: dict[str, Any]) -> str:
        missing = context.get("missing_data") or context.get("warning_badges") or context.get("warnings") or context.get("data_quality_warning")
        if isinstance(missing, list) and missing:
            return f"Missing or incomplete data to respect: {', '.join(map(str, missing[:6]))}."
        if isinstance(missing, str) and missing:
            return f"Missing or incomplete data to respect: {missing}."
        return "Missing or incomplete data may still exist; refresh market data and fundamentals before relying on this review."

    def _invalidation(self, context: dict[str, Any]) -> str:
        return str(
            context.get("invalidation_condition")
            or context.get("stop_loss_zone")
            or context.get("stop_loss_zone_considered")
            or "Invalidate the idea if price action or fundamentals contradict the original setup, especially on a close below the planned risk level."
        )

    def _score_label(self, value: Any) -> str:
        try:
            score = float(value)
        except (TypeError, ValueError):
            return "unknown"
        if score >= 70:
            return "strong but still needs manual review"
        if score >= 50:
            return "mixed and watchlist-only"
        return "weak or no clear setup"

    def _technical_setup(self, context: dict[str, Any]) -> dict[str, Any]:
        symbol = self._symbol(context)
        trend = context.get("trend", "unknown trend")
        score = context.get("technical_score", context.get("setup_score"))
        breakout = context.get("breakout_status", "breakout status unavailable")
        pullback = context.get("pullback_status", "pullback status unavailable")
        risk = context.get("risk_level", context.get("risk_label", "risk unavailable"))
        no_setup = str(context.get("final_category", "")).lower() in {"avoid", "no clear setup"} or self._score_label(score).startswith("weak")
        return {
            "summary": f"{symbol} has a {trend} technical profile with a {self._score_label(score)} score. Breakout read: {breakout}. Pullback read: {pullback}.",
            "bullish_case": [
                f"Technical score is {score if score is not None else 'not available'}, so any positive case must be treated as a watchlist idea.",
                str(context.get("explanation") or "The bullish case depends on trend, momentum, volume confirmation, and price holding above support."),
            ],
            "bearish_case": [
                f"Risk level is {risk}; that can override a good-looking chart.",
                "If volume, trend, or support confirmation is missing, the setup is not strong enough for action.",
            ],
            "risks": list(map(str, context.get("warning_badges", [])[:6])) or ["Data quality and market regime can change the setup quickly."],
            "invalidation_condition": self._invalidation(context),
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": [
                "Keep this as manual research only.",
                "Wait for confirmation if the setup is mixed.",
                "No good setup exists right now." if no_setup else "Write down the bearish case before adding to the watchlist.",
            ],
        }

    def _fundamental_score(self, context: dict[str, Any]) -> dict[str, Any]:
        symbol = self._symbol(context)
        scores = context.get("scores") if isinstance(context.get("scores"), dict) else {}
        score = scores.get("final_investing_score", context.get("fundamental_score"))
        risk = scores.get("risk_score", context.get("risk_score"))
        return {
            "summary": f"{symbol} has a fundamental score that is {self._score_label(score)}. Classification: {context.get('classification', 'not classified')}.",
            "bullish_case": [
                f"Quality score: {scores.get('quality_score', 'unavailable')}. Growth score: {scores.get('growth_score', 'unavailable')}.",
                str(context.get("explanation") or "The fundamental case needs durable growth, profitability, balance-sheet strength, and reasonable valuation."),
            ],
            "bearish_case": list(map(str, context.get("red_flags", [])[:5])) or ["Valuation, weak growth, debt, or stale fundamentals can invalidate the thesis."],
            "risks": [f"Fundamental risk score: {risk if risk is not None else 'unavailable'}", *list(map(str, context.get("valuation_warnings", [])[:4]))],
            "invalidation_condition": self._invalidation(context),
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": [
                "Prefer watchlist language until missing data is resolved.",
                "Compare valuation against growth quality before trusting the score.",
                "If red flags dominate, mark as rejected or no clear setup.",
            ],
        }

    def _watchlist_reason(self, context: dict[str, Any]) -> dict[str, Any]:
        symbol = self._symbol(context)
        return {
            "summary": f"{symbol} belongs on a watchlist only if the setup, risk, and data quality are all acceptable for manual review.",
            "bullish_case": list(map(str, context.get("bullish_reasons", [])[:5])) or [f"{symbol} may have enough positive evidence to monitor."],
            "bearish_case": list(map(str, context.get("bearish_risks", [])[:5])) or ["The bearish case is incomplete and must be written down before trusting the idea."],
            "risks": [f"Risk score: {context.get('risk_score', 'unavailable')}", f"Risk/reward: {context.get('risk_reward', 'unavailable')}"],
            "invalidation_condition": self._invalidation(context),
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Label it watchlist idea, not action.", "Do not hide rejection reasons.", "Refresh stale data before review."],
        }

    def _stock_rejected(self, context: dict[str, Any]) -> dict[str, Any]:
        symbol = self._symbol(context)
        reasons = context.get("rejection_reasons") or context.get("bearish_risks") or ["The evidence is not strong enough for watchlist approval."]
        return {
            "summary": f"{symbol} is rejected for watchlist use because the risk or evidence quality is not acceptable.",
            "bullish_case": list(map(str, context.get("bullish_reasons", [])[:4])) or ["There may be isolated positives, but they are not enough by themselves."],
            "bearish_case": list(map(str, reasons[:6] if isinstance(reasons, list) else [reasons])),
            "risks": list(map(str, context.get("warnings", [])[:5])) or ["The main risk is forcing a trade idea when no clear setup exists."],
            "invalidation_condition": self._invalidation(context),
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Respect the rejection.", "Do not average down the narrative.", "Revisit only after fresh data changes the evidence."],
        }

    def _risk_reward(self, context: dict[str, Any]) -> dict[str, Any]:
        rr = context.get("risk_reward")
        return {
            "summary": f"Risk/reward is {rr if rr is not None else 'unavailable'}; treat it as insufficient if the stop, target, or data quality is vague.",
            "bullish_case": [f"Entry review zone: {context.get('entry_zone', context.get('entry_zone_considered', 'unavailable'))}.", f"Target review zone: {context.get('target_zone', context.get('target_zone_considered', context.get('target_1', 'unavailable')))}."],
            "bearish_case": [f"Stop review zone: {context.get('stop_loss_zone', context.get('stop_loss_zone_considered', 'unavailable'))}.", "If the stop is arbitrary, the reward calculation is not useful."],
            "risks": ["Fees, gaps, slippage, poor liquidity, and stale prices can damage the apparent edge."],
            "invalidation_condition": self._invalidation(context),
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Reject setups with unclear stops.", "Require the downside case before listing upside targets."],
        }

    def _backtest_result(self, context: dict[str, Any]) -> dict[str, Any]:
        results = context.get("results") if isinstance(context.get("results"), dict) else context
        trades = results.get("number_of_trades", "unavailable")
        comparison = results.get("comparison_against_buy_and_hold")
        return {
            "summary": f"Backtest result after costs: {results.get('return_after_costs', 'unavailable')}. Total return: {results.get('total_return', 'unavailable')}%, max drawdown: {results.get('max_drawdown', 'unavailable')}%, trades: {trades}.",
            "bullish_case": [f"Profit factor: {results.get('profit_factor', 'unavailable')}.", f"Expectancy: {results.get('expectancy', 'unavailable')}."],
            "bearish_case": [f"Benchmark comparison: {comparison if comparison is not None else 'unavailable'}.", "A small sample, high drawdown, or fee drag can make the result unusable."],
            "risks": list(map(str, context.get("warnings", [])[:6])) or ["Historical tests do not guarantee future performance."],
            "invalidation_condition": "Invalidate the strategy research if out-of-sample results, drawdown, or costs contradict the backtest edge.",
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Check whether it beat the benchmark.", "Check whether return was worth drawdown.", "Check whether fees destroyed the edge."],
        }

    def _walk_forward_validation(self, context: dict[str, Any]) -> dict[str, Any]:
        return {
            "summary": f"Walk-forward robustness score is {context.get('robustness_score', 'unavailable')}; status is {context.get('strategy_status', 'unavailable')}.",
            "bullish_case": ["Positive out-of-sample windows support watchlist research only.", f"Sensitivity summary: {context.get('sensitivity_summary', {}).get('message', 'unavailable') if isinstance(context.get('sensitivity_summary'), dict) else 'unavailable'}."],
            "bearish_case": list(map(str, context.get("overfitting_warnings", [])[:6])) or ["No explicit warnings, but validation is still historical evidence only."],
            "risks": ["Regime shifts, small samples, and parameter sensitivity can break historical behavior."],
            "invalidation_condition": "Invalidate the validation claim if later windows fail, drawdown rises, or parameter changes reverse the result.",
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Prefer robust across time over best-looking return.", "Reject if only one window carries the result."],
        }

    def _overfitting_warning(self, context: dict[str, Any]) -> dict[str, Any]:
        return {
            "summary": "Overfitting risk exists when the strategy works only for narrow parameters, short periods, or one lucky market regime.",
            "bullish_case": ["If performance survives multiple windows and parameter changes, it may remain a watchlist research candidate."],
            "bearish_case": list(map(str, context.get("overfitting_warnings", context.get("warnings", []))[:6])) or ["The evidence may be too narrow to trust."],
            "risks": ["Parameter sensitivity, low trade count, high drawdown, and single-period dependence."],
            "invalidation_condition": "Invalidate the strategy if small parameter changes materially damage expectancy or drawdown.",
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Demand out-of-sample confirmation.", "Do not optimize until the backtest looks perfect."],
        }

    def _no_clear_setup(self, context: dict[str, Any]) -> dict[str, Any]:
        return {
            "summary": "No good setup exists right now. The correct output is patience, not a forced watchlist idea.",
            "bullish_case": list(map(str, context.get("bullish_reasons", [])[:3])) or ["There may be isolated positives, but not enough evidence for a clean setup."],
            "bearish_case": list(map(str, context.get("bearish_risks", context.get("rejection_reasons", []))[:6])) or ["The chart, risk/reward, fundamentals, or data quality are not aligned."],
            "risks": ["Forcing a setup usually hides risk and weakens the research process."],
            "invalidation_condition": self._invalidation(context),
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Mark no clear setup.", "Define what must improve before reconsidering.", "Keep it off action lists."],
        }

    def _weekly_research_mistakes(self, context: dict[str, Any]) -> dict[str, Any]:
        mistakes = context.get("mistake_breakdown") if isinstance(context.get("mistake_breakdown"), dict) else {}
        emotions = context.get("emotion_breakdown") if isinstance(context.get("emotion_breakdown"), dict) else {}
        common = sorted(mistakes.items(), key=lambda item: item[1], reverse=True)[:3]
        return {
            "summary": f"Reviewed {context.get('entry_count', 0)} research notes. Most common mistakes: {', '.join(label for label, _ in common) if common else 'not enough notes yet'}.",
            "bullish_case": list(map(str, context.get("coach_observations", [])[:4])) or ["Journaling creates a feedback loop if notes are specific."],
            "bearish_case": [f"Mistakes: {mistakes or 'none logged'}", f"Emotions: {emotions or 'none logged'}"],
            "risks": ["Repeating vague reasons, ignoring invalidation, or skipping bearish evidence weakens future decisions."],
            "invalidation_condition": "Invalidate any repeated research pattern that ignores its own written risk condition.",
            "missing_data_note": self._missing_data_note(context),
            "coach_actions": ["Write the rejection reason before the bullish reason.", "Tag mistakes consistently.", "Review whether watchlist ideas had enough data."],
        }


class OpenAIProvider(AIProvider):
    name = "openai-placeholder"

    def __init__(self) -> None:
        self.settings = get_settings()
        self.local = LocalRuleBasedAIProvider()

    def explain(self, task: str, context: dict[str, Any]) -> dict[str, Any]:
        payload = self.local.explain(task, context)
        payload["provider"] = self.name
        payload["summary"] = (
            "OpenAIProvider placeholder is configured to read OPENAI_API_KEY from .env, "
            "but this local build does not call paid APIs by default. "
            + payload["summary"]
        )
        payload["openai_configured"] = bool(self.settings.openai_api_key)
        return payload
