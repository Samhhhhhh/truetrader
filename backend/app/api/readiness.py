from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import StrategyReadinessRead
from app.services.strategy_readiness import StrategyReadinessService

router = APIRouter(prefix="/strategy-readiness", tags=["strategy-readiness"])


@router.get("", response_model=StrategyReadinessRead)
def check_strategy_readiness(
    strategy_name: str = "Swing Breakout Watchlist",
    market: str | None = None,
    db: Session = Depends(get_db),
):
    return StrategyReadinessService(db).check(strategy_name=strategy_name, market=market)
