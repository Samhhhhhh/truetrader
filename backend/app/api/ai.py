from fastapi import APIRouter

from app.ai import get_ai_provider
from app.schemas import AIExplanationRead, AIExplanationRequest

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/explain", response_model=AIExplanationRead)
def explain(payload: AIExplanationRequest):
    provider = get_ai_provider(payload.provider)
    return provider.explain(payload.task, payload.context)
