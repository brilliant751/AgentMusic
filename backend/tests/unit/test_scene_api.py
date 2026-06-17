from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_require_session(mocker):
    mock = mocker.patch("app.api.v1.scene.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_scene_service(mocker):
    mock = mocker.patch("app.api.v1.scene.scene_service")
    mock.activate.return_value = {
        "scene": "focus",
        "label": "专注",
        "tracks": [{"id": "1", "name": "Track 1", "artist": "Artist 1", "uri": "spotify:track:1"}],
        "ambient": True,
    }
    return mock


def test_activate_scene_success(client: TestClient, mock_require_session, mock_scene_service) -> None:
    response = client.post("/api/v1/scene/activate", json={"scene_id": "focus"})
    assert response.status_code == 200
    data = response.json()
    assert data["scene"] == "focus"
    assert data["label"] == "专注"
    assert len(data["tracks"]) == 1
    assert data["ambient"] is True


def test_activate_scene_invalid_id(client: TestClient, mock_require_session) -> None:
    response = client.post("/api/v1/scene/activate", json={"scene_id": "invalid_scene"})
    assert response.status_code == 400
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "INVALID_SCENE"


def test_activate_scene_missing_scene_id(client: TestClient, mock_require_session) -> None:
    response = client.post("/api/v1/scene/activate", json={})
    assert response.status_code == 422
