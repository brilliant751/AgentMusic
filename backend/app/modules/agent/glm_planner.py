from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

from zai import ZaiClient

from app.core.errors import AppError


@dataclass(frozen=True)
class PlannedCommand:
    tools: list[str]
    final_text: str


class GLMPlanner:
    def __init__(self) -> None:
        api_key = os.getenv("ZAI_API_KEY")
        if not api_key:
            raise AppError(code="ZAI_API_KEY_MISSING", message="ZAI_API_KEY is not configured", status_code=500)
        self._model = os.getenv("ZAI_MODEL", "glm-5.1")
        self._client = ZaiClient(api_key=api_key)

    def plan(self, text: str) -> PlannedCommand:
        schema_prompt = (
            "You are a music control planner. Output strict JSON only with keys tools and final_text. "
            "tools must be array of allowed tool names. allowed tools: "
            "next_track, previous_track, pause_playback, start_playback, generate_recommendations, save_recommendation_set."
        )
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": schema_prompt},
                {"role": "user", "content": text},
            ],
            temperature=0.1,
            max_tokens=300,
        )
        try:
            content = response.choices[0].message.content
            parsed = json.loads(content)
            tools = parsed.get("tools")
            final_text = parsed.get("final_text")
            if not isinstance(tools, list) or not all(isinstance(item, str) for item in tools):
                raise ValueError("tools invalid")
            if not isinstance(final_text, str) or not final_text.strip():
                raise ValueError("final_text invalid")
            return PlannedCommand(tools=tools, final_text=final_text.strip())
        except Exception as exc:
            raise AppError(code="AGENT_PLAN_PARSE_FAILED", message=f"GLM plan parse failed: {exc}", status_code=502)
