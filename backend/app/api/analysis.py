from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import FundamentalAnalysisRead, TechnicalAnalysisRead
from app.services.fundamentals import FundamentalAnalyzer
from app.services.technical import TechnicalAnalyzer

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.get("/technical/{symbol}", response_model=TechnicalAnalysisRead)
def technical_analysis(symbol: str, market: str | None = None, db: Session = Depends(get_db)):
    try:
        return TechnicalAnalyzer(db).analyze(symbol, market)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/fundamental/{symbol}", response_model=FundamentalAnalysisRead)
def fundamental_analysis(symbol: str, market: str | None = None, db: Session = Depends(get_db)):
    try:
        return FundamentalAnalyzer(db).analyze(symbol, market)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
