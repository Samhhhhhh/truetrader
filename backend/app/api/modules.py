from fastapi import APIRouter

from app.schemas import ModuleStatus
from app.services.modules import module_statuses

router = APIRouter(tags=["modules"])


@router.get("/modules", response_model=list[ModuleStatus])
def get_modules():
    return module_statuses()
