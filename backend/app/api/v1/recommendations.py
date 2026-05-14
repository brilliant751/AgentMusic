from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.db.session import create_session_factory
from app.repositories.recommendation_repository import RecommendationSetRecord, SQLiteRecommendationRepository
from app.repositories.session_repository import SQLiteSessionRepository

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


class RecommendationTrackItem(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=256)
    artist: str | None = Field(default=None, max_length=256)


class RecommendationHistoryCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=256)
    tracks: list[RecommendationTrackItem] = Field(default_factory=list)
    prompt: str | None = Field(default=None, max_length=2000)


def _require_session_id(request: Request) -> str:
    cookie_name = os.getenv("SESSION_COOKIE_NAME", "agentmusic_session")
    session_id = request.cookies.get(cookie_name)
    if not session_id:
        raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)

    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        session_record = SQLiteSessionRepository(db).get_by_id(session_id)

    if session_record is None:
        raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)
    return session_id


def _to_response(record: RecommendationSetRecord) -> dict[str, Any]:
    payload = json.loads(record.recommendations_json)
    return {
        "id": record.id,
        "title": payload.get("title", ""),
        "tracks": payload.get("tracks", []),
        "prompt": payload.get("prompt"),
        "createdAt": record.created_at.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
    }


@router.get("/history")
def list_history(request: Request) -> dict[str, Any]:
    session_id = _require_session_id(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        records = SQLiteRecommendationRepository(db).list_by_session_id(session_id)

    items = [_to_response(record) for record in records]
    return {"items": items, "total": len(items)}


@router.post("/history")
def create_history(payload: RecommendationHistoryCreateRequest, request: Request) -> dict[str, Any]:
    session_id = _require_session_id(request)
    now = datetime.utcnow()
    stored_payload = {
        "title": payload.title,
        "tracks": [item.model_dump() for item in payload.tracks],
        "prompt": payload.prompt,
    }

    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        created = SQLiteRecommendationRepository(db).add(
            RecommendationSetRecord(
                id=None,
                session_id=session_id,
                recommendations_json=json.dumps(stored_payload),
                created_at=now,
            )
        )

    return _to_response(created)


@router.get("/history/{recommendation_id}")
def get_history_detail(recommendation_id: int, request: Request) -> dict[str, Any]:
    session_id = _require_session_id(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        record = SQLiteRecommendationRepository(db).get_by_id_and_session_id(recommendation_id, session_id)

    if record is None:
        raise AppError(code="RESOURCE_NOT_FOUND", message="Recommendation history not found", status_code=404)

    return _to_response(record)
