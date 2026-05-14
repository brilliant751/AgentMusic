from __future__ import annotations

import os

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.errors import AppError
from app.db.session import create_session_factory
from app.repositories.session_repository import SQLiteSessionRepository

from .auth import router as auth_router
from .agent import router as agent_router
from .lyrics import router as lyrics_router
from .playback import router as playback_router
from .queue import router as queue_router
from .recommendations import router as recommendations_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(agent_router)
router.include_router(playback_router)
router.include_router(queue_router)
router.include_router(recommendations_router)
router.include_router(lyrics_router)


@router.get("/me")
def me(request: Request) -> JSONResponse:
    cookie_name = os.getenv("SESSION_COOKIE_NAME", "agentmusic_session")
    session_id = request.cookies.get(cookie_name)
    if not session_id:
        raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)

    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        session_record = SQLiteSessionRepository(db).get_by_id(session_id)

    if session_record is None:
        raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)

    return JSONResponse(
        status_code=200,
        content={
            "auth": {"connected": True},
            "user": {"id": session_record.user_id},
        },
    )
