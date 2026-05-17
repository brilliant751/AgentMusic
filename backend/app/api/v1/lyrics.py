from __future__ import annotations

import os
import re
from typing import Any

import httpx
from fastapi import APIRouter, Request

from app.modules.spotify_client import get_valid_access_token, spotify_client

from ._session import require_session

router = APIRouter(prefix="/lyrics", tags=["lyrics"])


@router.get("/current")
def get_current_lyrics(request: Request) -> dict[str, Any]:
    session = require_session(request)
    token = get_valid_access_token(session.user_id)
    playback = spotify_client.get_playback_state(token)
    track = playback.get("item") if isinstance(playback, dict) else None
    if not isinstance(track, dict):
        return {
            "lyrics": {
                "provider": "lrclib",
                "isAvailable": False,
                "track": {"id": None, "title": None, "artist": None},
                "lines": [],
            }
        }

    track_name = str(track.get("name") or "")
    artists = [artist.get("name") for artist in track.get("artists", []) if isinstance(artist, dict) and artist.get("name")]
    artist_name = artists[0] if artists else ""
    lines = _fetch_lrclib_lines(track_name=track_name, artist_name=artist_name)

    return {
        "lyrics": {
            "provider": "lrclib",
            "isAvailable": bool(lines),
            "track": {
                "id": track.get("id"),
                "title": track_name or None,
                "artist": artist_name or None,
            },
            "lines": lines,
        }
    }


def _fetch_lrclib_lines(*, track_name: str, artist_name: str) -> list[dict[str, Any]]:
    if not track_name:
        return []
    base_url = os.getenv("LRCLIB_BASE_URL", "https://lrclib.net")
    url = f"{base_url.rstrip('/')}/api/get"
    params = {"track_name": track_name}
    if artist_name:
        params["artist_name"] = artist_name

    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(url, params=params)
        if response.status_code >= 400:
            return []
        payload = response.json()
        synced = payload.get("syncedLyrics")
        if not isinstance(synced, str) or not synced.strip():
            return []
        return _parse_synced_lyrics(synced)
    except Exception:
        return []


def _parse_synced_lyrics(content: str) -> list[dict[str, Any]]:
    pattern = re.compile(r"^\[(\d+):(\d+(?:\.\d+)?)\](.*)$")
    parsed: list[tuple[int, str]] = []
    for raw_line in content.splitlines():
        match = pattern.match(raw_line.strip())
        if not match:
            continue
        minute = int(match.group(1))
        seconds = float(match.group(2))
        text = match.group(3).strip()
        start_ms = int((minute * 60 + seconds) * 1000)
        parsed.append((start_ms, text))

    lines: list[dict[str, Any]] = []
    for index, (start_ms, text) in enumerate(parsed):
        end_ms = parsed[index + 1][0] if index + 1 < len(parsed) else start_ms + 4000
        lines.append({"startMs": start_ms, "endMs": end_ms, "text": text})
    return lines
