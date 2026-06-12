from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1._session import require_session
from app.db.dependencies import get_db
from app.modules.persona_service import persona_service

router = APIRouter(prefix="/user", tags=["user"])


class NegativePreferencesRequest(BaseModel):
    items: list[str] = Field(default_factory=list, max_length=50)


@router.get("/persona")
def get_persona(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = require_session(request)
    return persona_service.get_persona(db, session.user_id)


@router.put("/negative-preferences")
def update_negative_preferences(payload: NegativePreferencesRequest, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = require_session(request)
    persona_service.update_negative_preferences(db, session.user_id, payload.items)
    return {"status": "ok"}
