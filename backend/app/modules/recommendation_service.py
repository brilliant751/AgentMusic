from __future__ import annotations

from typing import Any

from app.core.errors import AppError
from app.modules.spotify_client import get_valid_access_token, spotify_client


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
            raise AppError(code="RECOMMENDATION_SEED_MISSING", message="Unable to derive recommendation seeds from playback or prompt", status_code=400)

        payload = spotify_client.get_recommendations(
            access_token,
            seed_tracks=seed_tracks,
            seed_artists=seed_artists,
            seed_genres=seed_genres,
            limit=20,
        )
        tracks = []
        for item in payload.get("tracks", []):
            artists = [artist.get("name") for artist in item.get("artists", []) if isinstance(artist, dict) and artist.get("name")]
            tracks.append(
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "artist": ", ".join(artists),
                    "uri": item.get("uri"),
                }
            )

        title = f"Spotify Recs{f' - {prompt}' if prompt else ''}"
        return {"title": title, "prompt": prompt, "tracks": tracks}


recommendation_service = RecommendationService()
