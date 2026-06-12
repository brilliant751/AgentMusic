from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_session(mocker):
    mock = mocker.patch("app.api.v1.persona.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_persona_service(mocker):
    mock = mocker.patch("app.api.v1.persona.persona_service")
    mock.get_persona.return_value = {
        "language_breakdown": {"chinese": 0.68, "english": 0.25, "other": 0.07},
        "energy_profile": {"gentle": 70, "rhythmic": 40, "intense": 25},
        "negative_preferences": ["重金属", "死亡说唱"],
        "mood_timeline_7d": [{"date": "2026-05-18", "primary_mood": "relaxed", "energy_avg": 4}],
        "exploration_rate": 0.35,
        "weekly_delta": {"energy": "+5%", "exploration": "-2%", "mood_stability": "+8%"},
    }
    return mock


def test_get_persona(client: TestClient, mock_session, mock_persona_service) -> None:
    response = client.get("/api/v1/user/persona")
    assert response.status_code == 200
    data = response.json()
    assert "language_breakdown" in data
    assert "energy_profile" in data
    assert "negative_preferences" in data
    assert "mood_timeline_7d" in data
    assert data["language_breakdown"]["chinese"] == 0.68


def test_update_negative_preferences(client: TestClient, mock_session, mock_persona_service) -> None:
    response = client.put("/api/v1/user/negative-preferences", json={"items": ["重金属", "死亡说唱"]})
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    mock_persona_service.update_negative_preferences.assert_called_once()


def test_update_negative_preferences_empty(client: TestClient, mock_session, mock_persona_service) -> None:
    response = client.put("/api/v1/user/negative-preferences", json={"items": []})
    assert response.status_code == 200
