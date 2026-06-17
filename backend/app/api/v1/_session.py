from __future__ import annotations

import os

from fastapi import Request

from app.core.errors import AppError
from app.db.session import create_session_factory
from app.repositories.session_repository import SessionRecord, SQLiteSessionRepository


def require_session(request: Request) -> SessionRecord:
    cookie_name = os.getenv("SESSION_COOKIE_NAME", "agentmusic_session")
    session_id = request.cookies.get(cookie_name)
    if not session_id:
        raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)

    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        session_record = SQLiteSessionRepository(db).get_by_id(session_id)

    if session_record is None:
        raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)
    return session_record
