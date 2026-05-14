from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.main import app
from app.modules.music.service import idempotency_store, music_service


client = TestClient(app)


def setup_function() -> None:
    music_service.reset()
    idempotency_store.reset()


def test_get_playback_state() -> None:
    response = client.get("/api/v1/playback/state")

    assert response.status_code == 200
    payload = response.json()
    assert "playback" in payload
    assert payload["playback"]["isPlaying"] is False


def test_playback_control_invalid_action() -> None:
    response = client.post("/api/v1/playback/control", json={"action": "invalid"})

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"


def test_playback_control_invalid_params() -> None:
    response = client.post("/api/v1/playback/control", json={"action": "set_volume"})

    assert response.status_code == 400
    payload = response.json()
    assert payload["error"]["code"] == "INVALID_PLAYBACK_PARAMS"


def test_queue_add_remove_clear() -> None:
    add_response = client.post("/api/v1/queue/items", json={"uri": "spotify:track:test-1"})
    assert add_response.status_code == 200
    queue_item_id = add_response.json()["queueItemId"]

    queue_response = client.get("/api/v1/queue")
    assert queue_response.status_code == 200
    assert queue_response.json()["total"] == 1

    remove_response = client.delete(f"/api/v1/queue/items/{queue_item_id}")
    assert remove_response.status_code == 200
    assert remove_response.json()["removed"] is True

    client.post("/api/v1/queue/items", json={"uri": "spotify:track:test-2"})
    clear_response = client.request("DELETE", "/api/v1/queue/items", json={})
    assert clear_response.status_code == 200
    assert clear_response.json()["cleared"] == 1


def test_idempotency_key_replay_behavior() -> None:
    payload = {"uri": "spotify:track:test-replay", "idempotencyKey": "queue-add-1"}

    first = client.post("/api/v1/queue/items", json=payload)
    second = client.post("/api/v1/queue/items", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["queueItemId"] == second.json()["queueItemId"]

    queue_response = client.get("/api/v1/queue")
    assert queue_response.json()["total"] == 1


def test_idempotency_key_conflict_on_different_payload() -> None:
    first = client.post(
        "/api/v1/queue/items",
        json={"uri": "spotify:track:test-a", "idempotencyKey": "queue-add-conflict"},
    )
    second = client.post(
        "/api/v1/queue/items",
        json={"uri": "spotify:track:test-b", "idempotencyKey": "queue-add-conflict"},
    )

    assert first.status_code == 200
    assert second.status_code == 409
    payload = second.json()
    assert payload["error"]["code"] == "IDEMPOTENCY_KEY_CONFLICT"


def test_idempotency_key_isolated_across_endpoints() -> None:
    add = client.post(
        "/api/v1/queue/items",
        json={"uri": "spotify:track:test-scope", "idempotencyKey": "shared-key"},
    )
    clear = client.request(
        "DELETE",
        "/api/v1/queue/items",
        json={"idempotencyKey": "shared-key"},
    )

    assert add.status_code == 200
    assert clear.status_code == 200
    assert clear.json()["cleared"] == 1


def test_queue_remove_item_invalid_idempotency_key() -> None:
    response = client.delete("/api/v1/queue/items/any-id", params={"idempotencyKey": ""})

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"
