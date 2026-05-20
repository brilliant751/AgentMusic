from __future__ import annotations

import os

from fastapi import APIRouter, Request

from app.core.errors import AppError
from app.db.session import create_session_factory
from app.repositories.spotify_token_repository import SQLiteSpotifyTokenRepository

from ._session import require_session

router = APIRouter(prefix="/debug", tags=["debug"])


@router.get("/spotify-scopes")
def get_spotify_scopes(request: Request) -> dict[str, object]:
    session = require_session(request)
    required_scope_raw = os.getenv("SPOTIFY_SCOPE", "")
    required_scopes = [scope for scope in required_scope_raw.split(" ") if scope]

    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        token = SQLiteSpotifyTokenRepository(db).get_by_user_id(session.user_id)

    if token is None:
        raise AppError(code="SPOTIFY_TOKEN_NOT_FOUND", message="Spotify token not found for current user", status_code=401)

    granted_scopes = [scope for scope in (token.scope or "").split(" ") if scope]
    granted_set = set(granted_scopes)
    missing_scopes = [scope for scope in required_scopes if scope not in granted_set]

    return {
        "userId": session.user_id,
        "requiredScopes": required_scopes,
        "grantedScopes": granted_scopes,
        "missingScopes": missing_scopes,
        "hasAllRequiredScopes": len(missing_scopes) == 0,
    }
