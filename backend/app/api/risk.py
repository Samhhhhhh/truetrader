from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import RiskDashboardRead, RiskReviewRead
from app.services.risk import RiskEngine

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/settings")
def risk_settings(db: Session = Depends(get_db)) -> dict:
    return RiskEngine(db).settings_payload()


@router.get("/dashboard", response_model=RiskDashboardRead)
def risk_dashboard(market: str | None = None, db: Session = Depends(get_db)):
    return RiskEngine(db).dashboard(market=market)


@router.get("/review/{symbol}", response_model=RiskReviewRead)
def risk_review(symbol: str, market: str | None = None, db: Session = Depends(get_db)):
    try:
        return RiskEngine(db).review_symbol(symbol, market)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
