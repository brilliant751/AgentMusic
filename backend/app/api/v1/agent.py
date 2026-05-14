from __future__ import annotations

import os

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.db.session import create_session_factory
from app.modules.agent import agent_command_service
from app.modules.realtime.manager import realtime_manager
from app.repositories.chat_history_repository import SQLiteChatHistoryRepository
from app.repositories.recommendation_repository import SQLiteRecommendationRepository
from app.repositories.session_repository import SQLiteSessionRepository

router = APIRouter(prefix="/agent", tags=["agent"])


class AgentCommandRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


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


@router.post("/command")
async def command(payload: AgentCommandRequest, request: Request) -> dict[str, str]:
    session_id = _require_session_id(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        _, events = agent_command_service.execute(
            session_id=session_id,
            text=payload.text,
            chat_repo=SQLiteChatHistoryRepository(db),
            recommendation_repo=SQLiteRecommendationRepository(db),
        )

    for event in events:
        await realtime_manager.publish("playback", event)

    return {
        "requestId": request.state.request_id,
        "conversationId": session_id,
        "status": "accepted",
    }
