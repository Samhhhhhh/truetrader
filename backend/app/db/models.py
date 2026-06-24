from datetime import date, datetime, timezone

from sqlalchemy import BigInteger, Date, DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Symbol(Base, TimestampMixin):
    __tablename__ = "symbols"
    __table_args__ = (UniqueConstraint("ticker", "market", name="uq_symbol_ticker_market"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8), index=True)
    asset_type: Mapped[str] = mapped_column(String(16), default="stock", index=True)
    provider_symbol: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(64), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(128), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")

    candles: Mapped[list["Candle"]] = relationship(
        back_populates="symbol",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    latest_price: Mapped["LatestPrice | None"] = relationship(
        back_populates="symbol",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
    )
    fundamentals: Mapped[list["FundamentalSnapshot"]] = relationship(
        back_populates="symbol",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    watchlist_items: Mapped[list["WatchlistItem"]] = relationship(
        back_populates="symbol",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def symbol(self) -> str:
        return self.ticker


class Candle(Base, TimestampMixin):
    __tablename__ = "candles"
    __table_args__ = (UniqueConstraint("symbol_id", "timeframe", "date", name="uq_candle_symbol_timeframe_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol_id: Mapped[int] = mapped_column(ForeignKey("symbols.id", ondelete="CASCADE"), index=True)
    timeframe: Mapped[str] = mapped_column(String(16), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    open: Mapped[float | None] = mapped_column(Float, nullable=True)
    high: Mapped[float | None] = mapped_column(Float, nullable=True)
    low: Mapped[float | None] = mapped_column(Float, nullable=True)
    close: Mapped[float | None] = mapped_column(Float, nullable=True)
    adjusted_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    provider: Mapped[str] = mapped_column(String(32), default="unknown")
    is_adjusted: Mapped[bool] = mapped_column(default=False)

    symbol: Mapped[Symbol] = relationship(back_populates="candles")


class LatestPrice(Base, TimestampMixin):
    __tablename__ = "latest_prices"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol_id: Mapped[int] = mapped_column(ForeignKey("symbols.id", ondelete="CASCADE"), unique=True, index=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_change: Mapped[float | None] = mapped_column(Float, nullable=True)
    change_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), default="unknown")

    symbol: Mapped[Symbol] = relationship(back_populates="latest_price")


class FundamentalSnapshot(Base, TimestampMixin):
    __tablename__ = "fundamental_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol_id: Mapped[int] = mapped_column(ForeignKey("symbols.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(32), default="unknown")
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    market_cap: Mapped[float | None] = mapped_column(Float, nullable=True)
    trailing_pe: Mapped[float | None] = mapped_column(Float, nullable=True)
    forward_pe: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_to_book: Mapped[float | None] = mapped_column(Float, nullable=True)
    dividend_yield: Mapped[float | None] = mapped_column(Float, nullable=True)
    beta: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_json: Mapped[str] = mapped_column(Text, default="{}")

    symbol: Mapped[Symbol] = relationship(back_populates="fundamentals")


class Watchlist(Base, TimestampMixin):
    __tablename__ = "watchlists"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list["WatchlistItem"]] = relationship(
        back_populates="watchlist",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class WatchlistItem(Base):
    __tablename__ = "watchlist_items"
    __table_args__ = (UniqueConstraint("watchlist_id", "symbol_id", name="uq_watchlist_symbol"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    watchlist_id: Mapped[int] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"), index=True)
    symbol_id: Mapped[int] = mapped_column(ForeignKey("symbols.id", ondelete="CASCADE"), index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    watchlist: Mapped[Watchlist] = relationship(back_populates="items")
    symbol: Mapped[Symbol] = relationship(back_populates="watchlist_items")


class BacktestRun(Base, TimestampMixin):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), default="Strategy research backtest")
    strategy_name: Mapped[str] = mapped_column(String(128), index=True)
    market: Mapped[str | None] = mapped_column(String(8), nullable=True, index=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    parameters_json: Mapped[str] = mapped_column(Text, default="{}")
    results_json: Mapped[str] = mapped_column(Text, default="{}")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(32), default="completed", index=True)

    trades: Mapped[list["BacktestTrade"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class BacktestTrade(Base, TimestampMixin):
    __tablename__ = "backtest_trades"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("backtest_runs.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8), index=True)
    entry_date: Mapped[date] = mapped_column(Date, index=True)
    exit_date: Mapped[date] = mapped_column(Date, index=True)
    entry_price: Mapped[float] = mapped_column(Float)
    exit_price: Mapped[float] = mapped_column(Float)
    quantity: Mapped[float] = mapped_column(Float)
    gross_pnl: Mapped[float] = mapped_column(Float)
    net_pnl: Mapped[float] = mapped_column(Float)
    return_pct: Mapped[float] = mapped_column(Float)
    holding_period_days: Mapped[int] = mapped_column()
    exit_reason: Mapped[str] = mapped_column(String(64))
    costs: Mapped[float] = mapped_column(Float, default=0.0)

    run: Mapped[BacktestRun] = relationship(back_populates="trades")


class ValidationRun(Base, TimestampMixin):
    __tablename__ = "validation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_name: Mapped[str] = mapped_column(String(128), index=True)
    market: Mapped[str | None] = mapped_column(String(8), nullable=True, index=True)
    parameters_json: Mapped[str] = mapped_column(Text, default="{}")
    results_json: Mapped[str] = mapped_column(Text, default="{}")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    robustness_score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(80), default="needs more testing", index=True)


class ResearchJournalEntry(Base, TimestampMixin):
    __tablename__ = "research_journal_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_date: Mapped[date] = mapped_column(Date, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8), index=True)
    idea_type: Mapped[str] = mapped_column(String(32), index=True)
    strategy: Mapped[str | None] = mapped_column(String(128), nullable=True)
    setup_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    technical_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    fundamental_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason_for_adding: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason_for_rejecting: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_zone_considered: Mapped[str | None] = mapped_column(Text, nullable=True)
    stop_loss_zone_considered: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_zone_considered: Mapped[str | None] = mapped_column(Text, nullable=True)
    future_review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    mistake_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    emotion_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    user_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags_json: Mapped[str] = mapped_column(Text, default="[]")
    screenshot_path: Mapped[str | None] = mapped_column(Text, nullable=True)
