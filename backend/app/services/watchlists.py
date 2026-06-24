import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import BACKEND_ROOT
from app.db.models import Symbol, Watchlist, WatchlistItem
from app.schemas import SymbolCreate, WatchlistCreate
from app.services.market_data import MarketDataService


SEED_WATCHLIST_PATH = BACKEND_ROOT / "app" / "seed" / "watchlist.json"


class WatchlistService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_watchlists(self) -> list[Watchlist]:
        return list(
            self.db.scalars(
                select(Watchlist)
                .options(selectinload(Watchlist.items).selectinload(WatchlistItem.symbol))
                .order_by(Watchlist.name)
            )
        )

    def get_watchlist(self, watchlist_id: int) -> Watchlist:
        watchlist = self.db.scalar(
            select(Watchlist)
            .options(selectinload(Watchlist.items).selectinload(WatchlistItem.symbol))
            .where(Watchlist.id == watchlist_id)
        )
        if watchlist is None:
            raise ValueError("Watchlist not found.")
        return watchlist

    def get_default_watchlist(self) -> Watchlist:
        watchlist = self.db.scalar(select(Watchlist).where(Watchlist.name == "Core Watchlist"))
        if watchlist is None:
            watchlist = self.create_watchlist(
                WatchlistCreate(
                    name="Core Watchlist",
                    description="Seeded Indian and US stocks, ETFs, and indices for manual research.",
                )
            )
        return self.get_watchlist(watchlist.id)

    def create_watchlist(self, payload: WatchlistCreate) -> Watchlist:
        existing = self.db.scalar(select(Watchlist).where(Watchlist.name == payload.name))
        if existing:
            return existing
        watchlist = Watchlist(name=payload.name, description=payload.description)
        self.db.add(watchlist)
        self.db.commit()
        self.db.refresh(watchlist)
        return watchlist

    def add_symbol(self, watchlist_id: int, symbol_id: int, notes: str | None = None) -> Watchlist:
        watchlist = self.get_watchlist(watchlist_id)
        symbol = self.db.get(Symbol, symbol_id)
        if symbol is None:
            raise ValueError("Symbol not found.")
        existing = self.db.scalar(
            select(WatchlistItem).where(
                WatchlistItem.watchlist_id == watchlist_id,
                WatchlistItem.symbol_id == symbol_id,
            )
        )
        if existing is None:
            self.db.add(WatchlistItem(watchlist_id=watchlist_id, symbol_id=symbol_id, notes=notes))
            self.db.commit()
        return self.get_watchlist(watchlist.id)

    def remove_symbol(self, watchlist_id: int, symbol_id: int) -> Watchlist:
        watchlist = self.get_watchlist(watchlist_id)
        item = self.db.scalar(
            select(WatchlistItem).where(
                WatchlistItem.watchlist_id == watchlist_id,
                WatchlistItem.symbol_id == symbol_id,
            )
        )
        if item is not None:
            self.db.delete(item)
            self.db.commit()
        return self.get_watchlist(watchlist.id)


def load_seed_watchlist(db: Session, seed_path: Path = SEED_WATCHLIST_PATH) -> None:
    if not seed_path.exists():
        return

    existing_items = db.scalar(select(WatchlistItem.id).limit(1))
    if existing_items:
        return

    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    watchlist_service = WatchlistService(db)
    market_service = MarketDataService(db)
    watchlist = watchlist_service.create_watchlist(
        WatchlistCreate(
            name=payload.get("name", "Core Watchlist"),
            description=payload.get("description"),
        )
    )
    for item in payload.get("symbols", []):
        symbol = market_service.add_symbol(SymbolCreate(**item))
        watchlist_service.add_symbol(watchlist.id, symbol.id, notes=item.get("notes"))
