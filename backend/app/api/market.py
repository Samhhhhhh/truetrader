from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import MarketOverview
from app.services.market_data import MarketDataService

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/overview", response_model=MarketOverview)
def get_market_overview(db: Session = Depends(get_db)):
    return MarketDataService(db).get_market_overview()
