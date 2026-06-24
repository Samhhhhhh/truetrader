from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import ProviderStatusRead
from app.services.provider_status import ProviderStatusService

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("/status", response_model=list[ProviderStatusRead])
def provider_status(db: Session = Depends(get_db)):
    return ProviderStatusService(db).statuses()
