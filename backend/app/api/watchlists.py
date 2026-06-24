from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import WatchlistCreate, WatchlistItemCreate, WatchlistRead
from app.services.watchlists import WatchlistService

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


@router.get("", response_model=list[WatchlistRead])
def list_watchlists(db: Session = Depends(get_db)):
    return WatchlistService(db).list_watchlists()


@router.post("", response_model=WatchlistRead, status_code=status.HTTP_201_CREATED)
def create_watchlist(payload: WatchlistCreate, db: Session = Depends(get_db)):
    return WatchlistService(db).create_watchlist(payload)


@router.get("/default", response_model=WatchlistRead)
def get_default_watchlist(db: Session = Depends(get_db)):
    return WatchlistService(db).get_default_watchlist()


@router.get("/{watchlist_id}", response_model=WatchlistRead)
def get_watchlist(watchlist_id: int, db: Session = Depends(get_db)):
    try:
        return WatchlistService(db).get_watchlist(watchlist_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{watchlist_id}/items", response_model=WatchlistRead)
def add_watchlist_item(watchlist_id: int, payload: WatchlistItemCreate, db: Session = Depends(get_db)):
    try:
        return WatchlistService(db).add_symbol(watchlist_id, payload.symbol_id, payload.notes)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{watchlist_id}/items/{symbol_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_watchlist_item(watchlist_id: int, symbol_id: int, db: Session = Depends(get_db)) -> Response:
    try:
        WatchlistService(db).remove_symbol(watchlist_id, symbol_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
