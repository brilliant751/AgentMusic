from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.errors import AppError
from app.modules.music.service import music_service
from app.modules.recommendation_service import recommendation_service
from app.repositories.chat_history_repository import ChatMessageRecord, ChatHistoryRepository
from app.repositories.recommendation_repository import RecommendationRepository, RecommendationSetRecord

ALLOWED_TOOLS = {
    "next_track",
    "previous_track",
    "pause_playback",
    "start_playback",
    "generate_recommendations",
    "save_recommendation_set",
}


@dataclass(frozen=True)
class AgentPlan:
    tools: list[str]
    final_text: str


class DeterministicPlanner:
    def plan(self, text: str) -> AgentPlan:
        normalized = text.strip()
        if not normalized:
            raise AppError(code="AGENT_COMMAND_NOT_UNDERSTOOD", message="Command text is required", status_code=400)

        if "推荐" in normalized:
            return AgentPlan(
                tools=["generate_recommendations", "save_recommendation_set"],
                final_text="已为你生成推荐列表。",
            )
        if "下一首" in normalized:
            return AgentPlan(tools=["next_track"], final_text="已切换到下一首。")
        if "暂停" in normalized:
            return AgentPlan(tools=["pause_playback"], final_text="已暂停播放。")
        if "播放" in normalized:
            return AgentPlan(tools=["start_playback"], final_text="已开始播放。")
        if "上一首" in normalized:
            return AgentPlan(tools=["previous_track"], final_text="已切换到上一首。")

        raise AppError(
            code="AGENT_COMMAND_NOT_UNDERSTOOD",
            message="Command is not recognized by the deterministic planner",
            status_code=400,
        )


class AgentCommandService:
    def __init__(self) -> None:
        provider = os.getenv("AGENT_PROVIDER", "rule").strip().lower()
        if provider == "glm":
            from .glm_planner import GLMPlanner
            self._planner: Any = GLMPlanner()
        else:
            self._planner = DeterministicPlanner()

    def plan(self, text: str) -> AgentPlan:
        planned = self._planner.plan(text)
        return AgentPlan(tools=planned.tools, final_text=planned.final_text)

    def ensure_tools_allowed(self, tools: list[str]) -> None:
        for tool in tools:
            if tool not in ALLOWED_TOOLS:
                raise AppError(
                    code="AGENT_TOOL_NOT_ALLOWED",
                    message=f"Tool is not allowed: {tool}",
                    status_code=400,
                )

    def execute(
        self,
        *,
        session_id: str,
        user_id: str,
        text: str,
        chat_repo: ChatHistoryRepository,
        recommendation_repo: RecommendationRepository,
    ) -> tuple[str, list[dict[str, Any]]]:
        plan = self.plan(text)
        self.ensure_tools_allowed(plan.tools)

        now = datetime.utcnow()
        chat_repo.add(ChatMessageRecord(session_id=session_id, role="user", content=text, created_at=now))

        events: list[dict[str, Any]] = []
        recommendation_payload: dict[str, Any] | None = None
        for tool in plan.tools:
            step_result: dict[str, Any] = {"ok": True}
            if tool == "next_track":
                step_result = music_service.control_playback("next", {}, user_id)
            elif tool == "previous_track":
                step_result = music_service.control_playback("previous", {}, user_id)
            elif tool == "pause_playback":
                step_result = music_service.control_playback("pause", {}, user_id)
            elif tool == "start_playback":
                step_result = music_service.control_playback("play", {}, user_id)
            elif tool == "generate_recommendations":
                recommendation_payload = recommendation_service.generate(user_id=user_id, prompt=text)
                step_result = recommendation_payload
            elif tool == "save_recommendation_set":
                if recommendation_payload is None:
                    recommendation_payload = recommendation_service.generate(user_id=user_id, prompt=text)
                created = recommendation_repo.add(
                    RecommendationSetRecord(
                        id=None,
                        session_id=session_id,
                        recommendations_json=json.dumps(recommendation_payload, ensure_ascii=False),
                        created_at=datetime.utcnow(),
                    )
                )
                step_result = {"recommendationSetId": created.id}

            events.append(
                {
                    "type": "agent.step",
                    "payload": {
                        "tool": tool,
                        "result": step_result,
                    },
                }
            )

            playback = step_result.get("playback")
            if isinstance(playback, dict):
                events.append({"type": "playback.updated", "payload": playback})

        chat_repo.add(
            ChatMessageRecord(
                session_id=session_id,
                role="assistant",
                content=plan.final_text,
                created_at=datetime.utcnow(),
            )
        )

        final_event = {
            "type": "agent.final",
            "payload": {
                "text": plan.final_text,
            },
        }
        events.append(final_event)
        return plan.final_text, events


agent_command_service = AgentCommandService()
