from dataclasses import fields

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import ValidationRequest, ValidationRunRead, ValidationRunSummaryRead
from app.services.validation import ValidationConfig, StrategyValidationService, WalkForwardWindow

router = APIRouter(prefix="/validation", tags=["validation"])


def _config_from_request(payload: ValidationRequest) -> ValidationConfig:
    values = payload.model_dump()
    values["windows"] = [WalkForwardWindow(**window) for window in values.get("windows", [])]
    allowed = {field.name for field in fields(ValidationConfig)}
    return ValidationConfig(**{key: value for key, value in values.items() if key in allowed})


@router.post("/walk-forward", response_model=ValidationRunRead, status_code=status.HTTP_201_CREATED)
def walk_forward_validation(payload: ValidationRequest, db: Session = Depends(get_db)):
    try:
        return StrategyValidationService(db).validate(_config_from_request(payload))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/latest", response_model=list[ValidationRunSummaryRead])
def latest_validations(db: Session = Depends(get_db)):
    return StrategyValidationService(db).latest()
