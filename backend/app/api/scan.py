from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import StrategyIdeaRead
from app.services.strategy_scanner import StrategyScanner

router = APIRouter(tags=["scan"])
scanner_router = APIRouter(prefix="/scanner", tags=["scanner"])


@router.get("/scan/breakouts", response_model=list[StrategyIdeaRead])
def scan_breakouts(db: Session = Depends(get_db)):
    return StrategyScanner(db).scan_filter("breakouts")


@router.get("/scan/pullbacks", response_model=list[StrategyIdeaRead])
def scan_pullbacks(db: Session = Depends(get_db)):
    return StrategyScanner(db).scan_filter("pullbacks")


@router.get("/scan/trending", response_model=list[StrategyIdeaRead])
def scan_trending(db: Session = Depends(get_db)):
    return StrategyScanner(db).scan_filter("trending")


@router.get("/scan/near-support", response_model=list[StrategyIdeaRead])
def scan_near_support(db: Session = Depends(get_db)):
    return StrategyScanner(db).scan_filter("near-support")


@router.get("/scan/near-resistance", response_model=list[StrategyIdeaRead])
def scan_near_resistance(db: Session = Depends(get_db)):
    return StrategyScanner(db).scan_filter("near-resistance")


@router.get("/scan/high-relative-volume", response_model=list[StrategyIdeaRead])
def scan_high_relative_volume(db: Session = Depends(get_db)):
    return StrategyScanner(db).scan_filter("high-relative-volume")


@router.get("/scan/52-week-high-watchlist", response_model=list[StrategyIdeaRead])
def scan_52_week_high_watchlist(db: Session = Depends(get_db)):
    return StrategyScanner(db).scan_filter("52-week-high-watchlist")


@scanner_router.get("/ideas", response_model=list[StrategyIdeaRead])
def scanner_ideas(
    market: str | None = None,
    strategy: str | None = None,
    db: Session = Depends(get_db),
):
    return StrategyScanner(db).scan(market=market, strategy=strategy)
