from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request

from app.modules.music.service import music_service

from ._session import require_session

router = APIRouter(prefix="/playlists", tags=["playlists"])


@router.get("")
def get_playlists(
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    session = require_session(request)
    return music_service.get_playlists(session.user_id, limit=limit, offset=offset)


@router.get("/{playlist_id}/tracks")
def get_playlist_tracks(
    playlist_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    session = require_session(request)
    return music_service.get_playlist_tracks(playlist_id, session.user_id, limit=limit, offset=offset)
