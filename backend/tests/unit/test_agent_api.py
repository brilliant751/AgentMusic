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
        recs = SQLiteRecommendationRepository(db).list_by_user_id("user-agent")

    assert len(chats) == 2
    assert chats[0].role == "user"
    assert chats[1].role == "assistant"
    assert len(recs) == 1
    assert recs[0].user_id == "user-agent"


def test_agent_auto_persists_recommendations_when_plan_has_no_save_step(monkeypatch, tmp_path, client) -> None:
    from app.modules.agent.service import AgentPlan

    db_path = tmp_path / "agent_auto_persist_recommendation.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    monkeypatch.setattr(
        "app.modules.agent.service.recommendation_service.generate",
        lambda **_: {
            "title": "auto-recs",
            "prompt": "我想听轻快一点的",
            "tracks": [{"id": "1", "name": "A", "artist": "B", "uri": "spotify:track:1"}],
        },
    )
    monkeypatch.setattr(
        "app.modules.agent.service.agent_command_service.plan",
        lambda _text, context=None: AgentPlan(
            tools=["generate_recommendations"],
            final_text="已为您生成一些轻快欢快的音乐推荐。",
        ),
    )

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "我想听轻快一点的"})
    assert response.status_code == 200

    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        recs = SQLiteRecommendationRepository(db).list_by_user_id("user-agent")

    assert len(recs) == 1
    assert recs[0].user_id == "user-agent"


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


def test_agent_playlist_command_calls_playlist_tool(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_playlist.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    monkeypatch.setattr(
        "app.modules.agent.service.music_service.get_playlists",
        lambda user_id, limit=20, offset=0: {
            "items": [{"id": "p1", "name": "My Playlist", "uri": "spotify:playlist:p1"}],
            "limit": limit,
            "offset": offset,
            "total": 1,
        },
    )

    published: list[tuple[str, str, str | None]] = []

    async def _fake_publish(channel: str, event: dict) -> int:
        tool = event.get("payload", {}).get("tool")
        published.append((channel, event["type"], tool))
        return 1

    monkeypatch.setattr("app.api.v1.agent.realtime_manager.publish", _fake_publish)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "获取我的歌单"})

    assert response.status_code == 200
    assert ("playback", "agent.step", "get_user_playlists") in published


def test_agent_play_specific_track_uses_search_and_play_tool(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_play_track.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    monkeypatch.setattr("app.modules.agent.service.get_valid_access_token", lambda *_: "mock-token")
    monkeypatch.setattr(
        "app.modules.agent.service.spotify_client.search_track",
        lambda *_args, **_kwargs: {
            "tracks": {
                "items": [
                    {
                        "id": "track-1",
                        "uri": "spotify:track:track-1",
                        "name": "蓝雨",
                        "artists": [{"name": "歌手A"}],
                    }
                ]
            }
        },
    )
    monkeypatch.setattr(
        "app.modules.agent.service.music_service.control_playback",
        lambda action, params, user_id: {
            "ok": True,
            "playback": {
                "isPlaying": True,
                "progressMs": 0,
                "durationMs": 180000,
                "volumePercent": 50,
                "repeatMode": "off",
                "shuffle": False,
                "currentTrack": {"id": "track-1", "uri": params["uris"][0], "name": "蓝雨", "artists": ["歌手A"]},
            },
        }
        if action == "play"
        else {"ok": False},
    )

    published: list[tuple[str, str, str | None]] = []

    async def _fake_publish(channel: str, event: dict) -> int:
        tool = event.get("payload", {}).get("tool")
        published.append((channel, event["type"], tool))
        return 1

    monkeypatch.setattr("app.api.v1.agent.realtime_manager.publish", _fake_publish)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "播放 蓝雨"})

    assert response.status_code == 200
    assert ("playback", "agent.step", "search_and_play_track") in published


def test_agent_companion_response_has_actions(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_companion.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    monkeypatch.setattr(
        "app.modules.agent.service.recommendation_service.generate",
        lambda **_: {
            "title": "companion-recs",
            "prompt": "今天想被音乐陪一下",
            "tracks": [{"id": "1", "name": "Song A", "artist": "Artist A", "uri": "spotify:track:1"}],
        },
    )

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "今天想被音乐陪一下", "mode": "companion"})

    assert response.status_code == 200
    body = response.json()
    assert "empathy" in body
    assert "reason" in body
    assert "actions" in body
    assert {"empathy", "reason", "actions"}.issubset(body.keys())
    assert len(body["actions"]) > 0
    assert [action["label"] for action in body["actions"][:2]] == ["立即播放", "再轻一点"]
    assert body["actions"][0]["type"] == "play_track"
    assert body["actions"][0]["payload"]["track_id"] == "1"
    assert body["actions"][1]["type"] == "refine"


def test_agent_non_companion_response_shape_unchanged(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_non_companion_shape.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    session_id = _seed_session(database_url)
    client.cookies.set("agentmusic_session", session_id)

    response = client.post("/api/v1/agent/command", json={"text": "你能做什么"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "accepted"
    assert body["conversationId"] == session_id
    assert isinstance(body["finalText"], str)


def test_create_conversation_creates_new_session_and_sets_cookie(monkeypatch, tmp_path, client) -> None:
    db_path = tmp_path / "agent_create_conversation.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    original_session_id = _seed_session(database_url, session_id="session-original")
    client.cookies.set("agentmusic_session", original_session_id)

    response = client.post("/api/v1/agent/conversations")

    assert response.status_code == 200
    body = response.json()
    assert body["conversationId"] != original_session_id
    assert body["startedAt"]
    assert response.cookies.get("agentmusic_session") == body["conversationId"]

    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        new_session = SQLiteSessionRepository(db).get_by_id(body["conversationId"])

    assert new_session is not None
    assert new_session.user_id == "user-agent"
