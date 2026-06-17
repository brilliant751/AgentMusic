from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.core.errors import AppError
from app.modules.spotify_client import get_valid_access_token, spotify_client

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScenePreset:
    scene_id: str
    label: str
    energy_min: int
    energy_max: int
    bpm_min: int
    bpm_max: int
    genre_hints: list[str]
    ambient: bool


# fmt: off
SCENE_PRESETS: dict[str, ScenePreset] = {
    "focus": ScenePreset("focus", "专注", 2, 4, 60, 80, ["lofi", "classical", "ambient", "instrumental"], True),
    "workout": ScenePreset("workout", "运动", 8, 10, 120, 160, ["electronic", "hip-hop", "rock", "high-energy"], False),
    "sleep": ScenePreset("sleep", "睡前", 1, 2, 50, 70, ["acoustic", "piano", "ambient", "nature"], True),
    "commute": ScenePreset("commute", "通勤", 5, 7, 90, 120, ["pop", "indie", "R&B", "mid-energy"], False),
    "rainy": ScenePreset("rainy", "雨天", 2, 4, 60, 90, ["post-rock", "piano", "jazz", "atmospheric"], True),
    "healing": ScenePreset("healing", "疗愈", 3, 5, 65, 85, ["vocal", "warm-acoustic", "folk", "healing"], False),
}
# fmt: on


class SceneService:
    def activate(self, user_id: str, scene_id: str, mode: str = "replace") -> dict[str, Any]:
        preset = SCENE_PRESETS.get(scene_id)
        if preset is None:
            raise AppError(code="INVALID_SCENE", message=f"Unknown scene: {scene_id}", status_code=400)

        access_token = get_valid_access_token(user_id)

        # Use genre hints as seed_genres
        seed_genres = preset.genre_hints[:3]

        try:
            payload = spotify_client.get_recommendations(
                access_token,
                seed_tracks=[],
                seed_artists=[],
                seed_genres=seed_genres,
                limit=10,
            )
            tracks = self._map_tracks(payload.get("tracks", []))
        except AppError:
            logger.warning("Scene %s: recommendations endpoint unavailable, falling back to search", scene_id)
            query = preset.genre_hints[0]
            search = spotify_client.search_track(access_token, f"{query} music", limit=10)
            items = (((search.get("tracks") or {}).get("items")) or [])
            tracks = self._map_tracks(items)

        return {
            "scene": scene_id,
            "label": preset.label,
            "tracks": tracks,
            "ambient": preset.ambient,
        }

    @staticmethod
    def _map_tracks(items: list[Any]) -> list[dict[str, Any]]:
        result = []
        for item in items:
            if not isinstance(item, dict):
                continue
            artists = [a.get("name") for a in item.get("artists", []) if isinstance(a, dict) and a.get("name")]
            result.append({
                "id": item.get("id"),
                "name": item.get("name"),
                "artist": ", ".join(artists),
                "uri": item.get("uri"),
            })
        return result


scene_service = SceneService()
