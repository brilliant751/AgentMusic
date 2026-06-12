from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.v1._session import require_session
from app.db.session import create_session_factory
from app.modules.scene_service import scene_service
from app.repositories.mood_log_repository import MoodLogRecord, SQLiteMoodLogRepository

router = APIRouter(prefix="/scene", tags=["scene"])


class SceneActivateRequest(BaseModel):
    scene_id: str = Field(min_length=1, max_length=32, pattern=r"^[a-z_]+$")
    mode: str = Field(default="replace", pattern=r"^(replace|queue)$")


@router.post("/activate")
def activate(payload: SceneActivateRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    result = scene_service.activate(
        user_id=session.user_id,
        scene_id=payload.scene_id,
        mode=payload.mode,
    )

    # Record mood log
    session_factory = create_session_factory()
    with session_factory() as db:
        repo = SQLiteMoodLogRepository(db)
        repo.add(MoodLogRecord(
            id=None,
            user_id=session.user_id,
            session_id=session.id,
            mood_label=None,
            energy_level=None,
            scene_id=payload.scene_id,
            source="scene",
            created_at=datetime.utcnow(),
        ))

    return result
