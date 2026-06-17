from __future__ import annotations

import logging
from typing import Any

from app.core.errors import AppError
from app.modules.spotify_client import get_valid_access_token, spotify_client

logger = logging.getLogger(__name__)


class RecommendationService:
    def generate(self, user_id: str, prompt: str | None = None) -> dict[str, Any]:
        access_token = get_valid_access_token(user_id)
        seed_tracks: list[str] = []
        seed_artists: list[str] = []
        seed_genres: list[str] = []

        playback = spotify_client.get_playback_state(access_token)
        track = playback.get("item") if isinstance(playback, dict) else None
        if isinstance(track, dict):
            if track.get("id"):
                seed_tracks.append(str(track["id"]))
            artists = track.get("artists") or []
            for artist in artists:
                if isinstance(artist, dict) and artist.get("id"):
                    seed_artists.append(str(artist["id"]))
                    break

        if prompt and not seed_tracks:
            search = spotify_client.search_track(access_token, prompt, limit=1)
            items = (((search.get("tracks") or {}).get("items")) or [])
            if items:
                first = items[0]
                if first.get("id"):
                    seed_tracks.append(str(first["id"]))

        if not seed_tracks and not seed_artists:
            raise AppError(
                code="RECOMMENDATION_SEED_MISSING",
                message="Unable to derive recommendation seeds from playback or prompt",
                status_code=400,
            )

        try:
            payload = spotify_client.get_recommendations(
                access_token,
                seed_tracks=seed_tracks,
                seed_artists=seed_artists,
                seed_genres=seed_genres,
                limit=20,
            )
            tracks = self._map_tracks(payload.get("tracks", []))
            title = f"Spotify Recs{f' - {prompt}' if prompt else ''}"
            return {"title": title, "prompt": prompt, "tracks": tracks}
        except AppError as exc:
            # Spotify Dev Mode may return 404 for /recommendations. Fallback to search-based mix.
            if exc.code == "SPOTIFY_API_ERROR" and exc.status_code == 404:
                logger.warning("Spotify recommendations endpoint unavailable, falling back to search-based recommendations")
                fallback_query = self._fallback_query(prompt, track)
                if not fallback_query:
                    raise AppError(
                        code="RECOMMENDATION_ENDPOINT_UNAVAILABLE",
                        message="Spotify recommendations endpoint is unavailable and no fallback query is available",
                        status_code=503,
                    ) from exc
                search = spotify_client.search_track(access_token, fallback_query, limit=10)
                items = (((search.get("tracks") or {}).get("items")) or [])
                tracks = self._map_tracks(items)
                return {
                    "title": f"Spotify Search Mix - {fallback_query}",
                    "prompt": prompt,
                    "tracks": tracks,
                }
            raise

    @staticmethod
    def _fallback_query(prompt: str | None, playback_track: dict[str, Any] | None) -> str | None:
        if prompt and prompt.strip():
            return prompt.strip()
        if not isinstance(playback_track, dict):
            return None
        name = playback_track.get("name")
        if not isinstance(name, str) or not name.strip():
            return None
        artists = playback_track.get("artists") or []
        first_artist = None
        for artist in artists:
            if isinstance(artist, dict) and isinstance(artist.get("name"), str) and artist.get("name"):
                first_artist = artist["name"]
                break
        if first_artist:
            return f"{name} {first_artist}"
        return name

    @staticmethod
    def _map_tracks(items: list[Any]) -> list[dict[str, Any]]:
        tracks = []
        for item in items:
            if not isinstance(item, dict):
                continue
            artists = [artist.get("name") for artist in item.get("artists", []) if isinstance(artist, dict) and artist.get("name")]
            tracks.append(
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "artist": ", ".join(artists),
                    "uri": item.get("uri"),
                }
            )
        return tracks


recommendation_service = RecommendationService()
