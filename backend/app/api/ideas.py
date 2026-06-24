from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import IdeaRead
from app.services.ideas import IdeaService

router = APIRouter(prefix="/ideas", tags=["ideas"])


@router.get("", response_model=list[IdeaRead])
def get_ideas(watchlist_id: int | None = None, db: Session = Depends(get_db)):
    return IdeaService(db).generate_ideas(watchlist_id=watchlist_id)
