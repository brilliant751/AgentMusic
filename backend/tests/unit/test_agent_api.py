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
from app.modules.music.service import music_service
from app.repositories.chat_history_repository import SQLiteChatHistoryRepository
from app.repositories.recommendation_repository import SQLiteRecommendationRepository
from app.repositories.session_repository import SessionRecord, SQLiteSessionRepository


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _seed_session(database_url: str, session_id: str = "agent-session") -> str:
    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        SQLiteSessionRepository(db).create(
            SessionRecord(
                id=session_id,
                user_id="user-agent",
                started_at=datetime.utcnow(),
                ended_at=None,
                metadata_json="{}",
            )
        )
    return session_id


def test_agent_command_accepted(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_accepted.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)
    music_service.reset()

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "下一首"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "accepted"
    assert payload["conversationId"] == session_id
    assert payload["requestId"]


def test_agent_command_previous_track_accepted(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_previous.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    published: list[tuple[str, str, str | None]] = []

    async def _fake_publish(channel: str, event: dict) -> int:
        tool = event.get("payload", {}).get("tool")
        published.append((channel, event["type"], tool))
        return 1

    monkeypatch.setattr("app.api.v1.agent.realtime_manager.publish", _fake_publish)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "上一首"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "accepted"
    assert payload["conversationId"] == session_id
    assert ("playback", "agent.step", "previous_track") in published
    assert any(event_type == "agent.final" for _, event_type, _ in published)


def test_agent_command_unrecognized_action(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_unknown.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "帮我打开天气"})

    assert response.status_code == 400
    payload = response.json()
    assert payload["error"]["code"] == "AGENT_COMMAND_NOT_UNDERSTOOD"


def test_agent_recommendation_persistence(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_recommendation.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    monkeypatch.setattr(
        "app.modules.agent.service.recommendation_service.generate",
        lambda **_: {
            "title": "recs",
            "prompt": "给我推荐点歌",
            "tracks": [{"id": "1", "name": "A", "artist": "B", "uri": "spotify:track:1"}],
        },
    )

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "给我推荐点歌"})
    assert response.status_code == 200

    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        chats = SQLiteChatHistoryRepository(db).list_by_session_id(session_id)
        recs = SQLiteRecommendationRepository(db).list_by_session_id(session_id)

    assert len(chats) == 2
    assert chats[0].role == "user"
    assert chats[1].role == "assistant"
    assert len(recs) == 1


def test_agent_command_publishes_step_and_final_events(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_events.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    monkeypatch.setattr(
        "app.modules.agent.service.recommendation_service.generate",
        lambda **_: {
            "title": "recs",
            "prompt": "推荐一些通勤歌曲",
            "tracks": [{"id": "1", "name": "A", "artist": "B", "uri": "spotify:track:1"}],
        },
    )

    published: list[tuple[str, str]] = []

    async def _fake_publish(channel: str, event: dict) -> int:
        published.append((channel, event["type"]))
        return 1

    monkeypatch.setattr("app.api.v1.agent.realtime_manager.publish", _fake_publish)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "推荐一些通勤歌曲"})
    assert response.status_code == 200
    assert published
    assert ("playback", "agent.step") in published
    assert ("playback", "agent.final") in published
