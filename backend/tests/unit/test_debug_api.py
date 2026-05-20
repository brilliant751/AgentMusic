from datetime import datetime, timedelta
from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.db.init_db import init_db
from app.db.session import create_session_factory
from app.main import app
from app.repositories.session_repository import SessionRecord, SQLiteSessionRepository
from app.repositories.spotify_token_repository import SpotifyTokenRecord, SQLiteSpotifyTokenRepository


client = TestClient(app)


def _seed_session_and_token(database_url: str, session_id: str = "debug-session") -> str:
    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        SQLiteSessionRepository(db).create(
            SessionRecord(
                id=session_id,
                user_id="spotify-user-debug",
                started_at=datetime.utcnow(),
                ended_at=None,
                metadata_json="{}",
            )
        )
        SQLiteSpotifyTokenRepository(db).upsert(
            SpotifyTokenRecord(
                user_id="spotify-user-debug",
                access_token="acc",
                refresh_token="ref",
                expires_at=datetime.utcnow() + timedelta(hours=1),
                scope="user-read-email playlist-read-private",
            )
        )
    return session_id


def test_debug_spotify_scopes(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "debug_scopes.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("SPOTIFY_SCOPE", "user-read-email playlist-read-private playlist-read-collaborative")

    session_id = _seed_session_and_token(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.get("/api/v1/debug/spotify-scopes")

    assert response.status_code == 200
    payload = response.json()
    assert payload["userId"] == "spotify-user-debug"
    assert payload["hasAllRequiredScopes"] is False
    assert "playlist-read-collaborative" in payload["missingScopes"]
