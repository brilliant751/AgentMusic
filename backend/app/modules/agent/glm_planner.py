from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import dataclass
from typing import Any

from zai import ZaiClient

from app.core.errors import AppError

logger = logging.getLogger(__name__)


class GLMRateLimitError(Exception):
    """Custom exception for z.ai rate limit (429) errors."""
    pass


@dataclass(frozen=True)
class PlannedCommand:
    tools: list[str]
    final_text: str


class GLMPlanner:
    def __init__(self) -> None:
        api_key = os.getenv("ZAI_API_KEY")
        if not api_key:
            raise AppError(code="ZAI_API_KEY_MISSING", message="ZAI_API_KEY is not configured", status_code=500)
        self._model = os.getenv("ZAI_MODEL", "glm-4.7-flash")
        # Disable SDK's built-in retry to avoid nested retry loops
        # We handle retries at application layer to prevent rate limit amplification
        self._client = ZaiClient(api_key=api_key, max_retries=0)
        self._max_retries = 1  # Reduced from 2 to 1 since SDK retries are now disabled
        self._retry_delay_base = 2  # seconds, increased to give rate limit time to reset

    def plan(self, text: str, context: list[dict] | None = None) -> PlannedCommand:
        schema_prompt = (
            "You are a music control planner. Output strict JSON only with keys tools and final_text. "
            "tools must be array of allowed tool names. allowed tools: "
            "next_track, previous_track, pause_playback, start_playback, search_and_play_track, get_user_playlists, generate_recommendations, save_recommendation_set. "
            "If the user asks to play a specific song by name, prefer search_and_play_track over start_playback. "
            "If the user is asking what you can do, how to use you, greeting you, or making general conversation, "
            "return tools as an empty list and answer in final_text without invoking any tool."
        )

        # Build conversation context from history
        conversation_messages: list[dict] = [
            {"role": "system", "content": schema_prompt},
        ]
        if context:
            conversation_messages.extend(context)
        conversation_messages.append({"role": "user", "content": text})

        last_exception = None
        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.chat.completions.create(
                    model=self._model,
                    messages=conversation_messages,
                    temperature=0.1,
                    max_tokens=1024,
                )
                try:
                    message = response.choices[0].message
                    content = (message.content or "").strip()
                    reasoning_content = (getattr(message, "reasoning_content", None) or "").strip()

                    def extract_json_text(raw_text: str) -> str:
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

                    source_text = content or reasoning_content
                    if not source_text:
                        raise ValueError("empty model response")

                    parsed = json.loads(extract_json_text(source_text))
                    tools = parsed.get("tools")
                    final_text = parsed.get("final_text")
                    if not isinstance(tools, list) or not all(isinstance(item, str) for item in tools):
                        raise ValueError("tools invalid")
                    if not isinstance(final_text, str) or not final_text.strip():
                        raise ValueError("final_text invalid")
                    return PlannedCommand(tools=tools, final_text=final_text.strip())
                except Exception as exc:
                    preview = source_text[:400] if 'source_text' in locals() else "<empty>"
                    logger.warning("GLM response could not be parsed as planner JSON: %s", preview)
                    raise AppError(code="AGENT_PLAN_PARSE_FAILED", message=f"GLM plan parse failed: {exc}", status_code=502)
            except AppError:
                raise
            except Exception as exc:
                error_str = str(exc)
                last_exception = exc

                # Check if it's a rate limit error (429)
                if "429" in error_str or "Rate limit" in error_str or "APIReachLimitError" in type(exc).__name__:
                    if attempt < self._max_retries:
                        delay = self._retry_delay_base * (2 ** attempt)  # exponential backoff: 2s, 4s...
                        logger.warning(
                            f"GLM rate limit (429) hit on attempt {attempt + 1}/{self._max_retries + 1}. "
                            f"Waiting {delay}s before retry (SDK auto-retry disabled to prevent rate limit amplification). Error: {error_str}"
                        )
                        time.sleep(delay)
                        continue
                    else:
                        total_wait = sum(self._retry_delay_base * (2 ** i) for i in range(self._max_retries + 1))
                        logger.error(
                            f"GLM rate limit (429) persisted after {self._max_retries + 1} attempts "
                            f"(total wait: {total_wait}s). Will fallback to deterministic planner. Error: {error_str}"
                        )
                        raise GLMRateLimitError(f"Rate limit reached after retries: {error_str}") from exc
                else:
                    raise

        # Should not reach here, but just in case
        raise AppError(
            code="AGENT_PLAN_PARSE_FAILED",
            message=f"GLM plan failed after retries: {last_exception}",
            status_code=502
        )
