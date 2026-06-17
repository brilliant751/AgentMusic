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

    def get_playlists(self, user_id: str | None = None, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        if not user_id:
            raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)
        token = get_valid_access_token(user_id)
        payload = spotify_client.get_current_user_playlists(token, limit=limit, offset=offset)
        items: list[dict[str, Any]] = []
        for playlist in payload.get("items", []):
            if not isinstance(playlist, dict):
                continue
            owner = playlist.get("owner") or {}
            images = playlist.get("images") or []
            image_url = None
            if images and isinstance(images[0], dict):
                image_url = images[0].get("url")
            items.append(
                {
                    "id": playlist.get("id"),
                    "name": playlist.get("name"),
                    "uri": playlist.get("uri"),
                    "description": playlist.get("description"),
                    "isPublic": playlist.get("public"),
                    "isCollaborative": playlist.get("collaborative"),
                    "ownerName": owner.get("display_name"),
                    "tracksTotal": ((playlist.get("items") or {}).get("total") or (playlist.get("tracks") or {}).get("total") or 0),
                    "imageUrl": image_url,
                }
            )
        return {
            "items": items,
            "limit": payload.get("limit", limit),
            "offset": payload.get("offset", offset),
            "total": payload.get("total", len(items)),
        }

    def get_playlist_tracks(
        self, playlist_id: str, user_id: str | None = None, limit: int = 50, offset: int = 0
    ) -> dict[str, Any]:
        if not user_id:
            raise AppError(code="UNAUTHORIZED_SESSION", message="Session is not authorized", status_code=401)
        token = get_valid_access_token(user_id)
        try:
            payload = spotify_client.get_playlist_items(token, playlist_id, limit=limit, offset=offset)
        except AppError as exc:
            if exc.code == "SPOTIFY_API_ERROR" and exc.status_code == 403:
                raise AppError(
                    code="SPOTIFY_PLAYLIST_ITEMS_FORBIDDEN",
                    message=(
                        "Playlist items are not accessible. In Spotify Dev Mode, playlist contents may be available "
                        "only for playlists you own or collaborate on."
                    ),
                    status_code=403,
                ) from exc
            raise
        items: list[dict[str, Any]] = []
        for entry in payload.get("items", []):
            if not isinstance(entry, dict):
                continue
            item = entry.get("item") or entry.get("track")
            if not isinstance(item, dict):
                continue
            artists = [artist.get("name") for artist in item.get("artists", []) if isinstance(artist, dict)]
            album = item.get("album") if isinstance(item.get("album"), dict) else {}
            album_images = album.get("images") if isinstance(album.get("images"), list) else []
            image_url = None
            if album_images and isinstance(album_images[0], dict):
                image_url = album_images[0].get("url")
            items.append(
                {
                    "id": item.get("id"),
                    "uri": item.get("uri"),
                    "name": item.get("name"),
                    "artists": artists,
                    "durationMs": item.get("duration_ms"),
                    "imageUrl": image_url,
                }
            )
        return {
            "items": items,
            "limit": payload.get("limit", limit),
            "offset": payload.get("offset", offset),
            "total": payload.get("total", len(items)),
        }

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
        album = item.get("album") if isinstance(item.get("album"), dict) else {}
        images = album.get("images") if isinstance(album.get("images"), list) else []
        image_url = None
        if images and isinstance(images[0], dict):
            image_url = images[0].get("url")
        return {
            "id": item.get("id"),
            "uri": item.get("uri"),
            "name": item.get("name"),
            "artists": artists,
            "imageUrl": image_url,
        }

    @staticmethod
    def _map_queue_item(item: dict[str, Any]) -> dict[str, Any]:
        return {
            "queueItemId": item.get("uri") or item.get("id"),
            "uri": item.get("uri"),
            "name": item.get("name"),
            "artists": [artist.get("name") for artist in item.get("artists", []) if isinstance(artist, dict)],
        }
