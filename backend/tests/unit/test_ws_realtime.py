from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.main import app
from app.modules.realtime.manager import realtime_manager

client = TestClient(app)


def setup_function() -> None:
    import asyncio

    asyncio.run(realtime_manager.reset_for_tests())


def test_ws_subscribe_success() -> None:
    with client.websocket_connect("/ws") as websocket:
        connected = websocket.receive_json()
        assert connected["type"] == "connected"

        websocket.send_json({"type": "subscribe", "channels": ["playback", "lyrics"]})
        response = websocket.receive_json()

        assert response["type"] == "subscribed"
        assert response["channels"] == ["lyrics", "playback"]


def test_ws_ping_returns_pong() -> None:
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "ping"})
        response = websocket.receive_json()
        assert response == {"type": "pong"}


def test_publish_only_reaches_subscribed_connections() -> None:
    with client.websocket_connect("/ws") as ws_playback, client.websocket_connect("/ws") as ws_lyrics:
        ws_playback.receive_json()
        ws_lyrics.receive_json()

        ws_playback.send_json({"type": "subscribe", "channels": ["playback"]})
        ws_lyrics.send_json({"type": "subscribe", "channels": ["lyrics"]})
        ws_playback.receive_json()
        ws_lyrics.receive_json()

        import asyncio

        delivery_count = asyncio.run(
            realtime_manager.publish(
                "playback",
                {"type": "playback.updated", "payload": {"isPlaying": True}},
            )
        )
        assert delivery_count == 1

        event = ws_playback.receive_json()
        assert event["type"] == "playback.updated"
        assert event["payload"]["isPlaying"] is True


def test_ws_non_object_json_returns_system_error() -> None:
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        websocket.send_json([])
        response = websocket.receive_json()

        assert response["type"] == "system.error"
        assert response["error"]["code"] == "INVALID_MESSAGE_FORMAT"


def test_ws_invalid_json_does_not_crash_connection() -> None:
    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        websocket.send_text("not-json")
        response = websocket.receive_json()

        assert response["type"] == "system.error"
        assert response["error"]["code"] == "INVALID_JSON"

        websocket.send_json({"type": "ping"})
        pong = websocket.receive_json()
        assert pong == {"type": "pong"}
