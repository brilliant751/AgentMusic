from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass

from openai import OpenAI

from app.core.errors import AppError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PlannedCommand:
    tools: list[str]
    final_text: str


def _extract_json_text(raw_text: str) -> str:
    stripped = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        return stripped
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        return stripped[start : end + 1].strip()
    return stripped


class AgnesPlanner:
    def __init__(self) -> None:
        api_key = os.getenv("AGNES_API_KEY")
        if not api_key:
            raise AppError(code="AGNES_API_KEY_MISSING", message="AGNES_API_KEY is not configured", status_code=500)

        base_url = os.getenv("AGNES_BASE_URL")
        if not base_url:
            raise AppError(code="AGNES_BASE_URL_MISSING", message="AGNES_BASE_URL is not configured", status_code=500)

        self._model = os.getenv("AGNES_MODEL", "agnes-chat")
        self._client = OpenAI(api_key=api_key, base_url=base_url, max_retries=0)

    def plan(self, text: str, context: list[dict] | None = None) -> PlannedCommand:
        schema_prompt = (
            "You are a music control planner. Output strict JSON only with keys tools and final_text. "
            "tools must be array of allowed tool names. allowed tools: "
            "next_track, previous_track, pause_playback, start_playback, search_and_play_track, get_user_playlists, generate_recommendations, save_recommendation_set. "
            "If the user asks to play a specific song by name, prefer search_and_play_track over start_playback. "
            "If the user is asking what you can do, how to use you, greeting you, or making general conversation, "
            "return tools as an empty list and answer in final_text without invoking any tool."
        )

        conversation_messages: list[dict] = [{"role": "system", "content": schema_prompt}]
        if context:
            conversation_messages.extend(context)
        conversation_messages.append({"role": "user", "content": text})

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=conversation_messages,
                temperature=0.1,
                max_tokens=1024,
            )
            content = (response.choices[0].message.content or "").strip()
            if not content:
                raise ValueError("empty model response")

            parsed = json.loads(_extract_json_text(content))
            tools = parsed.get("tools")
            final_text = parsed.get("final_text")
            if not isinstance(tools, list) or not all(isinstance(item, str) for item in tools):
                raise ValueError("tools invalid")
            if not isinstance(final_text, str) or not final_text.strip():
                raise ValueError("final_text invalid")
            return PlannedCommand(tools=tools, final_text=final_text.strip())
        except AppError:
            raise
        except Exception as exc:
            raise AppError(code="AGENT_PLAN_PARSE_FAILED", message=f"Agnes plan failed: {exc}", status_code=502) from exc
