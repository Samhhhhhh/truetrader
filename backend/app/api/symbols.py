from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import CandleRead, LatestPriceRead, RefreshResult, SymbolCreate, SymbolRead, Timeframe
from app.services.market_data import MarketDataService

router = APIRouter(prefix="/symbols", tags=["symbols"])


@router.get("", response_model=list[SymbolRead])
def list_symbols(db: Session = Depends(get_db)) -> list:
    return MarketDataService(db).list_symbols()


@router.post("", response_model=SymbolRead, status_code=status.HTTP_201_CREATED)
def add_symbol(payload: SymbolCreate, db: Session = Depends(get_db)):
    try:
        return MarketDataService(db).add_symbol(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{symbol_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_symbol(symbol_id: int, db: Session = Depends(get_db)) -> Response:
    try:
        MarketDataService(db).remove_symbol(symbol_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{symbol_id}/refresh", response_model=RefreshResult)
def refresh_symbol(
    symbol_id: int,
    timeframe: Timeframe | None = None,
    period: str | None = Query(default=None, examples=["6mo", "1y", "2y", "5y"]),
    adjusted: bool = False,
    db: Session = Depends(get_db),
):
    try:
        return MarketDataService(db).refresh_symbol(
            symbol_id=symbol_id,
            timeframe=timeframe,
            period=period,
            adjusted=adjusted,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{symbol_id}/candles", response_model=list[CandleRead])
def get_candles(
    symbol_id: int,
    timeframe: Timeframe = "daily",
    limit: int = Query(default=365, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    try:
        return MarketDataService(db).get_candles(symbol_id=symbol_id, timeframe=timeframe, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{symbol_id}/latest", response_model=LatestPriceRead)
def get_latest_price(symbol_id: int, db: Session = Depends(get_db)):
    try:
        latest = MarketDataService(db).get_latest_price(symbol_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if latest is None:
        raise HTTPException(status_code=404, detail="No latest price stored. Refresh the symbol first.")
    return latest
