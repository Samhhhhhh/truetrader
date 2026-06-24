from dataclasses import fields

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import BacktestRequest, BacktestRunRead, BacktestRunSummaryRead
from app.services.backtesting import BacktestConfig, BacktestEngine

router = APIRouter(prefix="/backtests", tags=["backtests"])


def _config_from_request(payload: BacktestRequest) -> BacktestConfig:
    values = payload.model_dump()
    allowed = {field.name for field in fields(BacktestConfig)}
    return BacktestConfig(**{key: value for key, value in values.items() if key in allowed})


@router.post("/run", response_model=BacktestRunRead, status_code=status.HTTP_201_CREATED)
def run_backtest(payload: BacktestRequest, db: Session = Depends(get_db)):
    try:
        return BacktestEngine(db).run(_config_from_request(payload))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/runs", response_model=list[BacktestRunSummaryRead])
def list_backtest_runs(db: Session = Depends(get_db)):
    return BacktestEngine(db).list_runs()


@router.get("/runs/{run_id}", response_model=BacktestRunRead)
def get_backtest_run(run_id: int, db: Session = Depends(get_db)):
    try:
        return BacktestEngine(db).read_run(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
