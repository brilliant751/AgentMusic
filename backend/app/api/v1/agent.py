from __future__ import annotations

from datetime import datetime
import json
import os
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.modules.agent import agent_command_service
from app.modules.realtime.manager import realtime_manager
from app.repositories.chat_history_repository import SQLiteChatHistoryRepository
from app.repositories.recommendation_repository import SQLiteRecommendationRepository
from app.repositories.session_repository import SessionRecord, SQLiteSessionRepository

from ._session import require_session

router = APIRouter(prefix="/agent", tags=["agent"])


class AgentCommandRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    mode: str = Field(default="default")


@router.post("/command")
async def command(payload: AgentCommandRequest, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = require_session(request)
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


@router.post("/conversations")
async def create_conversation(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    session = require_session(request)
    started_at = datetime.utcnow()
    session_record = SQLiteSessionRepository(db).create(
        SessionRecord(
            id=str(uuid4()),
            user_id=session.user_id,
            started_at=started_at,
            ended_at=None,
            metadata_json=json.dumps({"provider": "spotify", "mode": "real"}),
        )
    )

    cookie_name = os.getenv("SESSION_COOKIE_NAME", "agentmusic_session")
    cookie_secure = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    response = JSONResponse(
        {
            "conversationId": session_record.id,
            "startedAt": session_record.started_at.isoformat() if session_record.started_at else None,
        }
    )
    response.set_cookie(
        key=cookie_name,
        value=session_record.id,
        httponly=True,
        samesite="lax",
        secure=cookie_secure,
        path="/",
    )
    return response


@router.get("/conversations")
async def list_conversations(request: Request, db: Session = Depends(get_db)) -> dict:
    session = require_session(request)
    session_repo = SQLiteSessionRepository(db)
    sessions = session_repo.list_by_user_id(session.user_id)

    chat_repo = SQLiteChatHistoryRepository(db)
    items = []
    for s in sessions:
        messages = chat_repo.list_by_session_id(s.id)
        # First user message as title, or fallback
        title = "(empty)"
        for msg in messages:
            if msg.role == "user":
                title = msg.content[:50]
                break
        items.append({
            "id": s.id,
            "title": title,
            "messageCount": len(messages),
            "startedAt": s.started_at.isoformat() if s.started_at else None,
        })
    return {"items": items, "total": len(items)}


@router.get("/conversations/{session_id}/messages")
async def get_conversation_messages(
    session_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    require_session(request)
    chat_repo = SQLiteChatHistoryRepository(db)
    records = chat_repo.list_by_session_id(session_id)
    messages = [
        {
            "role": r.role,
            "content": r.content,
            "createdAt": r.created_at.isoformat() if r.created_at else None,
        }
        for r in records
    ]
    return {"sessionId": session_id, "messages": messages}
