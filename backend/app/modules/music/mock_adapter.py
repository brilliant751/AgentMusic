from __future__ import annotations

from typing import Any
from uuid import uuid4

from .interface import MusicService


class MockMusicService(MusicService):
    def __init__(self) -> None:
        self._state: dict[str, Any] = {
            "isPlaying": False,
            "progressMs": 0,
            "durationMs": 180000,
            "volumePercent": 50,
            "repeatMode": "off",
            "shuffle": False,
            "currentTrack": {
                "id": "track-1",
                "uri": "spotify:track:mock-1",
                "name": "Mock Track 1",
                "artists": ["Mock Artist"],
            },
        }
        self._queue: list[dict[str, Any]] = []

    def reset(self) -> None:
        self.__init__()

    def get_playback_state(self, user_id: str | None = None) -> dict[str, Any]:
        return {"playback": dict(self._state)}

    def control_playback(self, action: str, params: dict[str, Any], user_id: str | None = None) -> dict[str, Any]:
        if action == "play":
            self._state["isPlaying"] = True
        elif action == "pause":
            self._state["isPlaying"] = False
        elif action == "next":
            self._state["progressMs"] = 0
            self._state["currentTrack"] = {
                "id": "track-next",
                "uri": "spotify:track:mock-next",
                "name": "Mock Next Track",
                "artists": ["Mock Artist"],
            }
        elif action == "previous":
            self._state["progressMs"] = 0
            self._state["currentTrack"] = {
                "id": "track-prev",
                "uri": "spotify:track:mock-prev",
                "name": "Mock Previous Track",
                "artists": ["Mock Artist"],
            }
        elif action == "seek_position":
            self._state["progressMs"] = int(params["positionMs"])
        elif action == "set_volume":
            self._state["volumePercent"] = int(params["volumePercent"])
        elif action == "set_repeat_mode":
            self._state["repeatMode"] = str(params["repeatMode"])
        elif action == "set_shuffle":
            self._state["shuffle"] = bool(params["shuffle"])

        return {"ok": True, "playback": dict(self._state)}

    def get_queue(self, user_id: str | None = None) -> dict[str, Any]:
        return {"items": list(self._queue), "total": len(self._queue)}

    def add_queue_item(self, uri: str, user_id: str | None = None) -> dict[str, Any]:
        item = {
            "queueItemId": str(uuid4()),
            "uri": uri,
        }
        self._queue.append(item)
        return item

    def remove_queue_item(self, queue_item_id: str, user_id: str | None = None) -> dict[str, Any]:
        removed = False
        kept: list[dict[str, Any]] = []
        for item in self._queue:
            if item["queueItemId"] == queue_item_id and not removed:
                removed = True
                continue
            kept.append(item)
        self._queue = kept
        return {"removed": removed}

    def clear_queue(self, user_id: str | None = None) -> dict[str, Any]:
        count = len(self._queue)
        self._queue = []
        return {"cleared": count}
