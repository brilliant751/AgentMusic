from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.v1._session import require_session
from app.db.session import create_session_factory
from app.modules.persona_service import persona_service

router = APIRouter(prefix="/user", tags=["user"])


class NegativePreferencesRequest(BaseModel):
    items: list[str] = Field(default_factory=list, max_length=50)


@router.get("/persona")
def get_persona(request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        return persona_service.get_persona(db, session.user_id)


@router.put("/negative-preferences")
def update_negative_preferences(payload: NegativePreferencesRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        persona_service.update_negative_preferences(db, session.user_id, payload.items)
    return {"status": "ok"}
