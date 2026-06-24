from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import JournalEntryCreate, JournalEntryRead, JournalReviewRead
from app.services.journal import ResearchJournalService

router = APIRouter(prefix="/journal", tags=["journal"])


@router.post("/entries", response_model=JournalEntryRead, status_code=status.HTTP_201_CREATED)
def create_entry(payload: JournalEntryCreate, db: Session = Depends(get_db)):
    return ResearchJournalService(db).create(payload.model_dump())


@router.get("/entries", response_model=list[JournalEntryRead])
def list_entries(symbol: str | None = None, market: str | None = None, db: Session = Depends(get_db)):
    return ResearchJournalService(db).list_entries(symbol=symbol, market=market)


@router.get("/review/weekly", response_model=JournalReviewRead)
def weekly_review(db: Session = Depends(get_db)):
    return ResearchJournalService(db).review("weekly")


@router.get("/review/monthly", response_model=JournalReviewRead)
def monthly_review(db: Session = Depends(get_db)):
    return ResearchJournalService(db).review("monthly")


@router.get("/export.csv")
def export_entries(db: Session = Depends(get_db)):
    csv_text = ResearchJournalService(db).export_csv()
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=truetrader-research-journal.csv"},
    )
