from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.db.init_db import init_db
from app.db.session import create_session_factory
from app.main import app
from app.core.errors import AppError
from app.repositories.session_repository import SessionRecord, SQLiteSessionRepository


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _seed_session(database_url: str, session_id: str = "test-session", user_id: str = "user-1") -> str:
    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        SQLiteSessionRepository(db).create(
            SessionRecord(
                id=session_id,
                user_id=user_id,
                started_at=datetime.utcnow(),
                ended_at=None,
                metadata_json="{}",
            )
        )
    return session_id


def test_recommendations_history_create_list_and_detail(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "recommendations_history.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    create_response = client.post(
        "/api/v1/recommendations/history",
        json={
            "title": "Night Drive",
            "prompt": "synthwave for late night",
            "tracks": [
                {"id": "track-1", "name": "Neon", "artist": "Artist A"},
                {"id": "track-2", "name": "Pulse", "artist": "Artist B"},
            ],
        },
    )

    assert create_response.status_code == 200
    created = create_response.json()
    assert created["id"]
    assert created["title"] == "Night Drive"
    assert created["prompt"] == "synthwave for late night"
    assert len(created["tracks"]) == 2
    assert created["createdAt"]

    list_response = client.get("/api/v1/recommendations/history")
    assert list_response.status_code == 200
    listed = list_response.json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == created["id"]

    detail_response = client.get(f"/api/v1/recommendations/history/{created['id']}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["id"] == created["id"]
    assert detail["title"] == "Night Drive"


def test_recommendations_history_detail_not_found(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "recommendations_history_not_found.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.get("/api/v1/recommendations/history/999999")

    assert response.status_code == 404
    payload = response.json()
    assert payload["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert payload["error"]["requestId"]


def test_recommendations_history_is_user_scoped(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "recommendations_user_scoped.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    owner_session = _seed_session(database_url, session_id="owner-session", user_id="user-owner")
    other_session = _seed_session(database_url, session_id="other-session", user_id="user-other")

    client.cookies.set("agentmusic_session", owner_session)
    create_response = client.post(
        "/api/v1/recommendations/history",
        json={"title": "Owner Mix", "prompt": "owner only", "tracks": [{"id": "t1", "name": "Song", "artist": "A"}]},
    )
    assert create_response.status_code == 200
    recommendation_id = create_response.json()["id"]

    client.cookies.set("agentmusic_session", other_session)
    list_response = client.get("/api/v1/recommendations/history")
    assert list_response.status_code == 200
    assert list_response.json()["items"] == []

    detail_response = client.get(f"/api/v1/recommendations/history/{recommendation_id}")
    assert detail_response.status_code == 404
    assert detail_response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_recommendations_history_unauthorized_without_session(client) -> None:
    response = client.get("/api/v1/recommendations/history")

    assert response.status_code == 401
    payload = response.json()
    assert payload["error"]["code"] == "UNAUTHORIZED_SESSION"


def test_lyrics_current_structure(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "lyrics_current.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    monkeypatch.setattr("app.api.v1.lyrics.get_valid_access_token", lambda *_: "token")
    monkeypatch.setattr("app.api.v1.lyrics.spotify_client.get_playback_state", lambda *_: {})

    response = client.get("/api/v1/lyrics/current")

    assert response.status_code == 200
    payload = response.json()
    assert "lyrics" in payload
    assert "provider" in payload["lyrics"]
    assert "isAvailable" in payload["lyrics"]
    assert "lines" in payload["lyrics"]
    assert isinstance(payload["lyrics"]["lines"], list)


def test_recommendations_generate_fallback_to_search_when_endpoint_unavailable(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "recommendations_generate_fallback.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    monkeypatch.setattr("app.modules.recommendation_service.get_valid_access_token", lambda *_: "token")
    monkeypatch.setattr(
        "app.modules.recommendation_service.spotify_client.get_playback_state",
        lambda *_: {
            "item": {
                "id": "seed-track",
                "name": "蓝雨",
                "artists": [{"id": "artist-1", "name": "歌手A"}],
            }
        },
    )
    monkeypatch.setattr(
        "app.modules.recommendation_service.spotify_client.get_recommendations",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AppError(code="SPOTIFY_API_ERROR", message="Spotify API failed (404) [GET /recommendations]", status_code=404)
        ),
    )
    monkeypatch.setattr(
        "app.modules.recommendation_service.spotify_client.search_track",
        lambda *_args, **_kwargs: {
            "tracks": {
                "items": [
                    {
                        "id": "track-1",
                        "name": "Track A",
                        "artists": [{"name": "Artist A"}],
                        "uri": "spotify:track:track-1",
                    }
                ]
            }
        },
    )

    response = client.post("/api/v1/recommendations/generate", json={"prompt": "通勤歌单"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["title"].startswith("Spotify Search Mix")
    assert len(payload["tracks"]) == 1
    assert payload["tracks"][0]["name"] == "Track A"
    assert payload["tracks"][0]["id"] == "track-1"
    assert payload["tracks"][0]["artist"] == "Artist A"
    assert payload["tracks"][0]["uri"] == "spotify:track:track-1"

    second_response = client.post("/api/v1/recommendations/generate", json={"prompt": "通勤歌单"})
    assert second_response.status_code == 200
    second_payload = second_response.json()
    assert second_payload["title"] == payload["title"]
    assert second_payload["tracks"] == payload["tracks"]
