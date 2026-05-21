from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.db.session import create_session_factory
from app.modules.recommendation_service import recommendation_service
from app.repositories.recommendation_repository import RecommendationSetRecord, SQLiteRecommendationRepository

from ._session import require_session

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


class RecommendationTrackItem(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=256)
    artist: str | None = Field(default=None, max_length=256)


class RecommendationHistoryCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=256)
    tracks: list[RecommendationTrackItem] = Field(default_factory=list)
    prompt: str | None = Field(default=None, max_length=2000)


class RecommendationGenerateRequest(BaseModel):
    prompt: str | None = Field(default=None, max_length=2000)


def _to_response(record: RecommendationSetRecord) -> dict[str, Any]:
    payload = json.loads(record.recommendations_json)
    return {
        "id": record.id,
        "title": payload.get("title", ""),
        "tracks": payload.get("tracks", []),
        "prompt": payload.get("prompt"),
        "createdAt": record.created_at.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
    }


@router.post("/generate")
def generate(payload: RecommendationGenerateRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    generated = recommendation_service.generate(user_id=session.user_id, prompt=payload.prompt)

    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        created = SQLiteRecommendationRepository(db).add(
            RecommendationSetRecord(
                id=None,
                user_id=session.user_id,
                session_id=session.id,
                recommendations_json=json.dumps(generated),
                created_at=datetime.utcnow(),
            )
        )

    return _to_response(created)


@router.get("/history")
def list_history(request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        records = SQLiteRecommendationRepository(db).list_by_user_id(session.user_id)

    items = [_to_response(record) for record in records]
    return {"items": items, "total": len(items)}


@router.post("/history")
def create_history(payload: RecommendationHistoryCreateRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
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
                user_id=session.user_id,
                session_id=session.id,
                recommendations_json=json.dumps(stored_payload),
                created_at=now,
            )
        )

    return _to_response(created)


@router.get("/history/{recommendation_id}")
def get_history_detail(recommendation_id: int, request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        record = SQLiteRecommendationRepository(db).get_by_id_and_user_id(recommendation_id, session.user_id)

    if record is None:
        raise AppError(code="RESOURCE_NOT_FOUND", message="Recommendation history not found", status_code=404)

    return _to_response(record)
