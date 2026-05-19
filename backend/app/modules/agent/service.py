from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.errors import AppError
from app.modules.music.service import music_service
from app.modules.recommendation_service import recommendation_service
from app.repositories.chat_history_repository import ChatMessageRecord, ChatHistoryRepository
from app.repositories.recommendation_repository import RecommendationRepository, RecommendationSetRecord

logger = logging.getLogger(__name__)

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
            self._glm_planner: Any = GLMPlanner()
            self._rule_planner = DeterministicPlanner()
            self._use_glm = True
        else:
            self._rule_planner = DeterministicPlanner()
            self._glm_planner = None
            self._use_glm = False

    @staticmethod
    def _is_conversational_query(text: str) -> bool:
        normalized = text.strip().lower()
        if not normalized:
            return False

        patterns = [
            r"你可以为我做什么",
            r"你能做什么",
            r"有什么功能",
            r"怎么用",
            r"帮我介绍",
            r"help",
            r"what can you do",
        ]
        return any(re.search(pattern, normalized, re.IGNORECASE) for pattern in patterns)

    def plan(self, text: str) -> AgentPlan:
        logger.info("Planning agent command for text=%r", text)

        if self._is_conversational_query(text):
            logger.info("Detected conversational/meta query, returning answer without tool execution")
            return AgentPlan(
                tools=[],
                final_text="我可以帮你控制音乐播放，比如播放、暂停、切歌、调节播放，以及生成和保存推荐列表。你也可以直接告诉我你想听什么。",
            )

        if not self._use_glm:
            planned = self._rule_planner.plan(text)
            return AgentPlan(tools=planned.tools, final_text=planned.final_text)

        # Try GLM first, fallback to rule planner on rate limit or errors
        try:
            planned = self._glm_planner.plan(text)
            logger.info("GLM plan produced tools=%s final_text=%r", planned.tools, planned.final_text)
            return AgentPlan(tools=planned.tools, final_text=planned.final_text)
        except Exception as exc:
            from .glm_planner import GLMRateLimitError

            if isinstance(exc, GLMRateLimitError):
                logger.warning(
                    f"GLM planner hit rate limit, falling back to deterministic planner. Error: {exc}"
                )
                try:
                    planned = self._rule_planner.plan(text)
                    return AgentPlan(tools=planned.tools, final_text=planned.final_text)
                except AppError:
                    raise AppError(
                        code="AGENT_PLAN_GLMFALLBACK_FAILED",
                        message="Both GLM and fallback planner failed. Try again later.",
                        status_code=503,
                    )
            else:
                raise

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
        logger.info("Executing agent plan tools=%s final_text=%r", plan.tools, plan.final_text)

        now = datetime.utcnow()
        chat_repo.add(ChatMessageRecord(session_id=session_id, role="user", content=text, created_at=now))

        events: list[dict[str, Any]] = []
        recommendation_payload: dict[str, Any] | None = None
        for tool in plan.tools:
            logger.info("Executing agent tool=%s", tool)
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
