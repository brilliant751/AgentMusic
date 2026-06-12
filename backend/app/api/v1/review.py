from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Request

from app.api.v1._session import require_session
from app.db.session import create_session_factory
from app.modules.review_service import review_service

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/daily")
def get_daily(request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        return review_service.get_daily(db, session.user_id)


@router.get("/weekly")
def get_weekly(request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        return review_service.get_weekly(db, session.user_id)
