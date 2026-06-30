from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.core.errors import AppError
from app.db.init_db import init_db
from app.db.session import create_session_factory
from app.modules.playlist_service import playlist_service
from app.repositories.spotify_token_repository import SpotifyTokenRecord, SQLiteSpotifyTokenRepository


def _seed_spotify_token(database_url: str, *, scope: str) -> None:
    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        SQLiteSpotifyTokenRepository(db).upsert(
            SpotifyTokenRecord(
                user_id="playlist-user",
                access_token="acc",
                refresh_token="ref",
                expires_at=datetime.utcnow() + timedelta(hours=1),
                scope=scope,
            )
        )


def test_generate_playlist_requires_playlist_modify_private_scope(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "playlist_service.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)

    monkeypatch.setenv("DATABASE_URL", database_url)
    _seed_spotify_token(
        database_url,
        scope="user-read-email playlist-read-private playlist-read-collaborative",
    )

    monkeypatch.setattr("app.modules.playlist_service.get_valid_access_token", lambda user_id: "acc")

    with pytest.raises(AppError) as exc_info:
        playlist_service.generate(user_id="playlist-user", prompt="今天很开心", count=5)

    assert exc_info.value.code == "SPOTIFY_SCOPE_MISSING"
    assert "playlist-modify-private" in exc_info.value.message
