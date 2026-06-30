from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.v1._session import require_session
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.modules.scene_service import scene_service
from app.repositories.mood_log_repository import MoodLogRecord, SQLiteMoodLogRepository

router = APIRouter(prefix="/scene", tags=["scene"])


SCENE_MOOD_MAP: dict[str, tuple[str, int]] = {
    "focus": ("focused", 6),
    "workout": ("energized", 9),
    "sleep": ("relaxed", 2),
    "commute": ("energized", 6),
    "rainy": ("relaxed", 3),
    "healing": ("relaxed", 4),
}


class SceneActivateRequest(BaseModel):
    scene_id: str = Field(min_length=1, max_length=32, pattern=r"^[a-z_]+$")
    mode: str = Field(default="replace", pattern=r"^(replace|queue)$")


@router.post("/activate")
def activate(payload: SceneActivateRequest, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = require_session(request)
    result = scene_service.activate(
        user_id=session.user_id,
        scene_id=payload.scene_id,
        mode=payload.mode,
    )
    mood_label, energy_level = SCENE_MOOD_MAP.get(payload.scene_id, ("unknown", 5))

    # Record mood log
    repo = SQLiteMoodLogRepository(db)
    repo.add(MoodLogRecord(
        id=None,
        user_id=session.user_id,
        session_id=session.id,
        mood_label=mood_label,
        energy_level=energy_level,
        scene_id=payload.scene_id,
        source="scene",
        created_at=datetime.utcnow(),
    ))

    return result
