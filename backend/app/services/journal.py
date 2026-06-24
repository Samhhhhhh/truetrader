from __future__ import annotations

import csv
import io
import json
from collections import Counter, defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Candle, ResearchJournalEntry, Symbol


class ResearchJournalService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, payload: dict) -> dict:
        entry = ResearchJournalEntry(
            entry_date=payload["entry_date"],
            symbol=payload["symbol"].upper(),
            market=payload["market"].upper(),
            idea_type=payload["idea_type"],
            strategy=payload.get("strategy"),
            setup_score=payload.get("setup_score"),
            risk_score=payload.get("risk_score"),
            technical_summary=payload.get("technical_summary"),
            fundamental_summary=payload.get("fundamental_summary"),
            reason_for_adding=payload.get("reason_for_adding"),
            reason_for_rejecting=payload.get("reason_for_rejecting"),
            entry_zone_considered=payload.get("entry_zone_considered"),
            stop_loss_zone_considered=payload.get("stop_loss_zone_considered"),
            target_zone_considered=payload.get("target_zone_considered"),
            future_review_notes=payload.get("future_review_notes"),
            mistake_category=payload.get("mistake_category"),
            emotion_category=payload.get("emotion_category"),
            user_notes=payload.get("user_notes"),
            tags_json=json.dumps(payload.get("tags", [])),
            screenshot_path=payload.get("screenshot_path"),
        )
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return self._read(entry)

    def list_entries(self, symbol: str | None = None, market: str | None = None, limit: int = 100) -> list[dict]:
        statement = select(ResearchJournalEntry)
        if symbol:
            statement = statement.where(ResearchJournalEntry.symbol == symbol.upper())
        if market:
            statement = statement.where(ResearchJournalEntry.market == market.upper())
        entries = list(self.db.scalars(statement.order_by(ResearchJournalEntry.entry_date.desc(), ResearchJournalEntry.id.desc()).limit(limit)))
        return [self._read(entry) for entry in entries]

    def review(self, period: str) -> dict:
        days = 30 if period == "monthly" else 7
        since = date.today() - timedelta(days=days)
        entries = list(
            self.db.scalars(
                select(ResearchJournalEntry)
                .where(ResearchJournalEntry.entry_date >= since)
                .order_by(ResearchJournalEntry.entry_date.desc())
            )
        )
        if not entries:
            return {
                "period": period,
                "entry_count": 0,
                "coach_observations": ["No notes in this period yet. Add research decisions to enable review."],
                "mistake_breakdown": {},
                "emotion_breakdown": {},
                "strategy_review": [],
                "later_price_movement": [],
            }
        movement = [self._later_price_move(entry) for entry in entries]
        movement = [item for item in movement if item is not None]
        coach = self._coach(entries, movement)
        return {
            "period": period,
            "entry_count": len(entries),
            "coach_observations": coach,
            "mistake_breakdown": dict(Counter(entry.mistake_category or "uncategorized" for entry in entries)),
            "emotion_breakdown": dict(Counter(entry.emotion_category or "uncategorized" for entry in entries)),
            "strategy_review": self._strategy_review(entries, movement),
            "later_price_movement": movement,
        }

    def export_csv(self) -> str:
        output = io.StringIO()
        fields = [
            "date",
            "symbol",
            "market",
            "idea_type",
            "strategy",
            "setup_score",
            "risk_score",
            "reason_for_adding",
            "reason_for_rejecting",
            "mistake_category",
            "emotion_category",
            "tags",
        ]
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for entry in self.list_entries(limit=1000):
            writer.writerow({field: entry.get(field) for field in fields})
        return output.getvalue()

    def _read(self, entry: ResearchJournalEntry) -> dict:
        return {
            "id": entry.id,
            "date": entry.entry_date,
            "symbol": entry.symbol,
            "market": entry.market,
            "idea_type": entry.idea_type,
            "strategy": entry.strategy,
            "setup_score": entry.setup_score,
            "risk_score": entry.risk_score,
            "technical_summary": entry.technical_summary,
            "fundamental_summary": entry.fundamental_summary,
            "reason_for_adding": entry.reason_for_adding,
            "reason_for_rejecting": entry.reason_for_rejecting,
            "entry_zone_considered": entry.entry_zone_considered,
            "stop_loss_zone_considered": entry.stop_loss_zone_considered,
            "target_zone_considered": entry.target_zone_considered,
            "future_review_notes": entry.future_review_notes,
            "mistake_category": entry.mistake_category,
            "emotion_category": entry.emotion_category,
            "user_notes": entry.user_notes,
            "tags": json.loads(entry.tags_json or "[]"),
            "screenshot_path": entry.screenshot_path,
            "created_at": entry.created_at,
            "updated_at": entry.updated_at,
        }

    def _later_price_move(self, entry: ResearchJournalEntry) -> dict | None:
        symbol = self.db.scalar(select(Symbol).where(Symbol.ticker == entry.symbol, Symbol.market == entry.market))
        if not symbol:
            return None
        first = self.db.scalar(
            select(Candle)
            .where(Candle.symbol_id == symbol.id, Candle.timeframe == "daily", Candle.date >= entry.entry_date)
            .order_by(Candle.date.asc())
        )
        latest = self.db.scalar(
            select(Candle)
            .where(Candle.symbol_id == symbol.id, Candle.timeframe == "daily")
            .order_by(Candle.date.desc())
        )
        if not first or not latest or not first.close or not latest.close:
            return None
        move = (float(latest.adjusted_close or latest.close) - float(first.adjusted_close or first.close)) / float(first.adjusted_close or first.close) * 100
        return {
            "symbol": entry.symbol,
            "market": entry.market,
            "idea_type": entry.idea_type,
            "strategy": entry.strategy or "unspecified",
            "note_date": entry.entry_date,
            "latest_candle_date": latest.date,
            "price_move_after_note_pct": round(move, 2),
            "interpretation": "later price movement after the research note, not executed result tracking",
        }

    def _coach(self, entries: list[ResearchJournalEntry], movement: list[dict]) -> list[str]:
        observations = []
        high_risk = [entry for entry in entries if (entry.risk_score or 0) >= 70]
        overextended = [entry for entry in entries if self._contains(entry, "overextended")]
        valuation = [entry for entry in entries if self._contains(entry, "valuation")]
        rejected_winners = [item for item in movement if item["idea_type"] == "rejected" and item["price_move_after_note_pct"] > 8]
        if high_risk:
            observations.append(f"{len(high_risk)} notes used high-risk setups; require stricter invalidation notes before watchlist use.")
        if overextended:
            observations.append("Several notes mention overextended conditions; watch for chasing extended moves.")
        if not valuation:
            observations.append("Valuation rarely appears in notes; long-term ideas may need deeper valuation review.")
        if rejected_winners:
            observations.append("Some rejected ideas later moved well; review whether rejection rules were too strict or data was incomplete.")
        repeated = Counter(entry.mistake_category for entry in entries if entry.mistake_category)
        if repeated:
            label, count = repeated.most_common(1)[0]
            observations.append(f"Most repeated mistake category: {label} ({count}).")
        if not observations:
            observations.append("No repeated issue is obvious yet; keep recording clear reasons and invalidation conditions.")
        return observations

    def _strategy_review(self, entries: list[ResearchJournalEntry], movement: list[dict]) -> list[dict]:
        grouped: dict[str, list[ResearchJournalEntry]] = defaultdict(list)
        for entry in entries:
            grouped[entry.strategy or "unspecified"].append(entry)
        moves_by_strategy: dict[str, list[float]] = defaultdict(list)
        for item in movement:
            moves_by_strategy[item["strategy"]].append(item["price_move_after_note_pct"])
        rows = []
        for strategy, strategy_entries in grouped.items():
            moves = moves_by_strategy.get(strategy, [])
            avg_move = round(sum(moves) / len(moves), 2) if moves else None
            rows.append(
                {
                    "strategy": strategy,
                    "notes": len(strategy_entries),
                    "average_later_price_move_pct": avg_move,
                    "review": self._strategy_message(avg_move, len(strategy_entries)),
                }
            )
        return sorted(rows, key=lambda item: item["notes"], reverse=True)

    def _strategy_message(self, avg_move: float | None, count: int) -> str:
        if count < 3:
            return "Needs more notes before judging usefulness."
        if avg_move is None:
            return "No later price data available."
        if avg_move > 5:
            return "Research notes were followed by constructive price movement; still validate with backtests."
        if avg_move < -5:
            return "Research notes were followed by weak price movement; review filters and risk rules."
        return "Mixed later movement; keep tracking and compare with validation results."

    def _contains(self, entry: ResearchJournalEntry, text: str) -> bool:
        blob = " ".join(
            value or ""
            for value in (
                entry.technical_summary,
                entry.fundamental_summary,
                entry.reason_for_adding,
                entry.reason_for_rejecting,
                entry.user_notes,
            )
        )
        return text.lower() in blob.lower()
