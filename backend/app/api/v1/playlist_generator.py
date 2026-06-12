from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1._session import require_session
from app.db.dependencies import get_db
from app.modules.playlist_service import playlist_service

router = APIRouter(prefix="/playlist", tags=["playlist"])


class PlaylistGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=500)
    count: int = Field(default=12, ge=1, le=50)


@router.post("/generate")
def generate(payload: PlaylistGenerateRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    return playlist_service.generate(
        user_id=session.user_id,
        prompt=payload.prompt,
        count=payload.count,
    )
