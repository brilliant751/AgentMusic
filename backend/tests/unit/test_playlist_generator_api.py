from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_require_session(mocker):
    mock = mocker.patch("app.api.v1.playlist_generator.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_playlist_service(mocker):
    mock = mocker.patch("app.api.v1.playlist_generator.playlist_service")
    mock.generate.return_value = {
        "playlist_id": "p123",
        "name": "测试歌单",
        "description": "AI 生成的测试歌单",
        "uri": "spotify:playlist:p123",
        "external_url": "https://open.spotify.com/playlist/p123",
        "tracks_count": 12,
    }
    return mock


def test_generate_playlist_success(client: TestClient, mock_require_session, mock_playlist_service) -> None:
    response = client.post("/api/v1/playlist/generate", json={"prompt": "周末爵士", "count": 10})
    assert response.status_code == 200
    data = response.json()
    assert data["playlist_id"] == "p123"
    assert data["name"] == "测试歌单"
    assert data["tracks_count"] == 12


def test_generate_playlist_missing_prompt(client: TestClient, mock_require_session) -> None:
    response = client.post("/api/v1/playlist/generate", json={})
    assert response.status_code == 422


def test_generate_playlist_too_many(client: TestClient, mock_require_session) -> None:
    response = client.post("/api/v1/playlist/generate", json={"prompt": "test", "count": 100})
    assert response.status_code == 422
