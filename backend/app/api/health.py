from fastapi import APIRouter

from app.core.disclaimer import NO_TRADING_CAPABILITY

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    return {"status": "ok", "safety": NO_TRADING_CAPABILITY}
