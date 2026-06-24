from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import OpportunityRankingResponse
from app.services.opportunities import OpportunityRankingService

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


@router.get("/rankings", response_model=OpportunityRankingResponse)
def opportunity_rankings(market: str | None = None, db: Session = Depends(get_db)):
    return OpportunityRankingService(db).rankings(market=market)
