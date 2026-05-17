from __future__ import annotations

from typing import Any

from app.core.errors import AppError
from app.modules.spotify_client import get_valid_access_token, spotify_client

from .interface import MusicService


class SpotifyMusicService(MusicService):
    def reset(self) -> None:
        return

    def get_playback_state(self, user_id: str | None = None) -> dict[str, Any]:
        if not user_id:
            raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)

        token = get_valid_access_token(user_id)
        payload = spotify_client.get_playback_state(token)
        return {"playback": self._map_playback(payload)}

    def control_playback(self, action: str, params: dict[str, Any], user_id: str | None = None) -> dict[str, Any]:
        if not user_id:
            raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)
        token = get_valid_access_token(user_id)
        spotify_client.control_playback(token, action, params)
        payload = spotify_client.get_playback_state(token)
        return {"ok": True, "playback": self._map_playback(payload)}

    def get_queue(self, user_id: str | None = None) -> dict[str, Any]:
        if not user_id:
            raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)
        token = get_valid_access_token(user_id)
        payload = spotify_client.get_queue(token)
        items = []
        for track in payload.get("queue", []):
            items.append(self._map_queue_item(track))
        return {"items": items, "total": len(items)}

    def add_queue_item(self, uri: str, user_id: str | None = None) -> dict[str, Any]:
        if not user_id:
            raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)
        token = get_valid_access_token(user_id)
        spotify_client.add_queue_item(token, uri)
        return {"queueItemId": uri, "uri": uri}

    def remove_queue_item(self, queue_item_id: str, user_id: str | None = None) -> dict[str, Any]:
        raise AppError(
            code="QUEUE_REMOVE_UNSUPPORTED",
            message="Spotify queue does not support removing specific queued items via API",
            status_code=400,
        )

    def clear_queue(self, user_id: str | None = None) -> dict[str, Any]:
        raise AppError(
            code="QUEUE_CLEAR_UNSUPPORTED",
            message="Spotify queue clear is not supported by API",
            status_code=400,
        )

    @staticmethod
    def _map_playback(payload: dict[str, Any]) -> dict[str, Any]:
        device = payload.get("device") or {}
        item = payload.get("item")
        return {
            "isPlaying": bool(payload.get("is_playing", False)),
            "progressMs": int(payload.get("progress_ms") or 0),
            "durationMs": int((item or {}).get("duration_ms") or 0),
            "volumePercent": int(device.get("volume_percent") or 0),
            "repeatMode": str(payload.get("repeat_state") or "off"),
            "shuffle": bool(payload.get("shuffle_state", False)),
            "currentTrack": SpotifyMusicService._map_track(item),
        }

    @staticmethod
    def _map_track(item: dict[str, Any] | None) -> dict[str, Any] | None:
        if not item:
            return None
        artists = [artist.get("name") for artist in item.get("artists", []) if isinstance(artist, dict) and artist.get("name")]
        return {
            "id": item.get("id"),
            "uri": item.get("uri"),
            "name": item.get("name"),
            "artists": artists,
        }

    @staticmethod
    def _map_queue_item(item: dict[str, Any]) -> dict[str, Any]:
        return {
            "queueItemId": item.get("uri") or item.get("id"),
            "uri": item.get("uri"),
            "name": item.get("name"),
            "artists": [artist.get("name") for artist in item.get("artists", []) if isinstance(artist, dict)],
        }
