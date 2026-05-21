from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.db.session import create_session_factory
from app.modules.agent import agent_command_service
from app.modules.realtime.manager import realtime_manager
from app.repositories.chat_history_repository import SQLiteChatHistoryRepository
from app.repositories.recommendation_repository import SQLiteRecommendationRepository

from ._session import require_session

router = APIRouter(prefix="/agent", tags=["agent"])


class AgentCommandRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    mode: str = Field(default="default")


@router.post("/command")
async def command(payload: AgentCommandRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        if payload.mode == "companion":
            companion_response = agent_command_service.build_companion_response(
                user_id=session.user_id,
                text=payload.text,
            )
            return companion_response

        final_text, events, recommendation_payload = agent_command_service.execute(
            session_id=session.id,
            user_id=session.user_id,
            text=payload.text,
            chat_repo=SQLiteChatHistoryRepository(db),
            recommendation_repo=SQLiteRecommendationRepository(db),
        )

    for event in events:
        await realtime_manager.publish("playback", event)

    response: dict[str, Any] = {
        "requestId": request.state.request_id,
        "conversationId": session.id,
        "status": "accepted",
        "finalText": final_text,
    }
    if isinstance(recommendation_payload, dict):
        tracks = recommendation_payload.get("tracks")
        if isinstance(tracks, list):
            response["recommendations"] = tracks
    return response
