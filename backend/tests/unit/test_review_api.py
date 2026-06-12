from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_session(mocker):
    mock = mocker.patch("app.api.v1.review.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_review_service(mocker):
    mock = mocker.patch("app.api.v1.review.review_service")
    mock.get_daily.return_value = {
        "date": "2026-05-24",
        "mood_timeline": [{"hour": 9, "mood": "focused", "energy": 6}],
        "primary_mood": "focused",
    }
    mock.get_weekly.return_value = {
        "week_start": "2026-05-18",
        "week_end": "2026-05-24",
        "energy_curve": [{"date": "2026-05-18", "primary_mood": "relaxed", "energy_avg": 4}],
        "top_tracks": [{"name": "Track 1", "artist": "Artist 1", "play_count": 5}],
        "best_recommendation": {"date": "2026-05-20", "track": {"name": "Best Track", "artist": "Best Artist"}},
        "ai_summary": "...",
    }
    return mock


def test_get_daily_review(client: TestClient, mock_session, mock_review_service) -> None:
    response = client.get("/api/v1/review/daily")
    assert response.status_code == 200
    data = response.json()
    assert data["date"] == "2026-05-24"
    assert data["primary_mood"] == "focused"


def test_get_weekly_review(client: TestClient, mock_session, mock_review_service) -> None:
    response = client.get("/api/v1/review/weekly")
    assert response.status_code == 200
    data = response.json()
    assert "week_start" in data
    assert "energy_curve" in data
    assert "top_tracks" in data
    assert "ai_summary" in data
