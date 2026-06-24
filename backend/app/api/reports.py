from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import ReportRead
from app.services.reports import ReportService

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=ReportRead)
def get_reports(
    start_date: date | None = None,
    end_date: date | None = None,
    market: str | None = None,
    strategy: str | None = None,
    symbol: str | None = None,
    idea_type: str | None = None,
    db: Session = Depends(get_db),
):
    return ReportService(db).build(
        start_date=start_date,
        end_date=end_date,
        market=market,
        strategy=strategy,
        symbol=symbol,
        idea_type=idea_type,
    )


@router.get("/export.csv")
def export_reports(
    start_date: date | None = None,
    end_date: date | None = None,
    market: str | None = None,
    strategy: str | None = None,
    symbol: str | None = None,
    idea_type: str | None = None,
    db: Session = Depends(get_db),
):
    csv_text = ReportService(db).export_csv(
        start_date=start_date,
        end_date=end_date,
        market=market,
        strategy=strategy,
        symbol=symbol,
        idea_type=idea_type,
    )
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=truetrader-reports.csv"},
    )
