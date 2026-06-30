from __future__ import annotations

import json
import logging
from typing import Any

from app.core.errors import AppError
from app.modules.spotify_client import get_valid_access_token, require_token_scopes, spotify_client

logger = logging.getLogger(__name__)


_PLAYLIST_NAME_PROMPT = """你是一个音乐播放列表命名专家。根据用户描述的主题，生成：
1. 一个中文列表名（4-10字，有品味）
2. 一句中文描述（10-20字）

用户主题：{prompt}

只返回JSON：
{{"name": "...", "description": "..."}}
"""


class PlaylistService:
    def generate(self, user_id: str, prompt: str, count: int = 12) -> dict[str, Any]:
        access_token = get_valid_access_token(user_id)
        require_token_scopes(user_id, ["playlist-modify-private"])

        # 1. Search tracks based on prompt
        search = spotify_client.search_track(access_token, prompt, limit=count)
        items = (((search.get("tracks") or {}).get("items")) or [])
        if not items:
            raise AppError(
                code="TRACK_SEARCH_EMPTY",
                message=f"No tracks found for prompt: {prompt}",
                status_code=404,
            )

        tracks = self._map_tracks(items)
        track_uris = [t["uri"] for t in tracks if t.get("uri")]

        # 2. Generate name + description via LLM
        name, description = self._generate_name_and_description(prompt)

        # 3. Create Spotify playlist
        playlist = spotify_client.create_playlist(access_token, name, description, public=False)

        # 4. Add tracks
        spotify_client.add_tracks_to_playlist(access_token, playlist["id"], track_uris)

        return {
            "playlist_id": playlist["id"],
            "name": name,
            "description": description,
            "uri": playlist.get("uri", ""),
            "external_url": playlist.get("external_urls", {}).get("spotify", ""),
            "tracks_count": len(tracks),
        }

    @staticmethod
    def _generate_name_and_description(prompt: str) -> tuple[str, str]:
        try:
            from zai import ZaiClient
            import os
            api_key = os.getenv("ZAI_API_KEY")
            if not api_key:
                raise ValueError("ZAI_API_KEY not configured")
            model = os.getenv("ZAI_MODEL", "glm-4.7-flash")
            client = ZaiClient(api_key=api_key, max_retries=0)
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "你是一个音乐播放列表命名专家。只返回JSON，不要多余文字。"},
                    {"role": "user", "content": _PLAYLIST_NAME_PROMPT.format(prompt=prompt)},
                ],
                temperature=0.3,
                max_tokens=256,
            )
            content = (response.choices[0].message.content or "").strip()
            import re
            fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", content, re.DOTALL | re.IGNORECASE)
            if fenced:
                content = fenced.group(1).strip()
            payload = json.loads(content)
            name = payload.get("name", f"{prompt} 精选")
            description = payload.get("description", f"AI 根据「{prompt}」生成的播放列表")
            return name, description
        except Exception as exc:
            logger.warning("LLM name generation failed, using fallback: %s", exc)
            return f"{prompt} 精选", f"AI 根据「{prompt}」生成的播放列表"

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


playlist_service = PlaylistService()
