from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.errors import AppError
from app.modules.companion.orchestrator import CompanionOrchestrator
from app.modules.music.service import music_service
from app.modules.recommendation_service import recommendation_service
from app.modules.spotify_client import get_valid_access_token, spotify_client
from app.repositories.chat_history_repository import ChatMessageRecord, ChatHistoryRepository
from app.repositories.recommendation_repository import RecommendationRepository, RecommendationSetRecord

logger = logging.getLogger(__name__)

ALLOWED_TOOLS = {
    "next_track",
    "previous_track",
    "pause_playback",
    "start_playback",
    "search_and_play_track",
    "get_user_playlists",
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
        if "歌单" in normalized or "playlist" in normalized.lower():
            if any(keyword in normalized for keyword in ("生成", "创建", "做", "定制")):
                return AgentPlan(
                    tools=["generate_recommendations", "save_recommendation_set"],
                    final_text="已根据你的需求生成歌单。",
                )
            return AgentPlan(tools=["get_user_playlists"], final_text="已帮你获取当前账号歌单。")
        if "下一首" in normalized:
            return AgentPlan(tools=["next_track"], final_text="已切换到下一首。")
        if "暂停" in normalized:
            return AgentPlan(tools=["pause_playback"], final_text="已暂停播放。")
        play_query = AgentCommandService._extract_play_query(normalized)
        if play_query:
            return AgentPlan(tools=["search_and_play_track"], final_text=f"正在为你播放 {play_query}。")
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
        self._rule_planner = DeterministicPlanner()
        self._glm_planner: Any = None
        self._agnes_planner: Any = None
        self._use_glm = False
        if provider == "glm":
            from .glm_planner import GLMPlanner
            from .openai_compatible_planner import AgnesPlanner

            try:
                self._glm_planner = GLMPlanner()
            except AppError as exc:
                logger.warning("GLM planner unavailable during init: %s", exc)

            try:
                self._agnes_planner = AgnesPlanner()
            except AppError as exc:
                logger.warning("Agnes planner unavailable during init: %s", exc)

            self._use_glm = self._glm_planner is not None or self._agnes_planner is not None

    @staticmethod
    def _extract_play_query(text: str) -> str | None:
        stripped = text.strip()
        match = re.search(r"(?:播放|放|来一首|听)\s*[:：]?\s*(.+)$", stripped, re.IGNORECASE)
        if match:
            candidate = match.group(1).strip(" 。！!？?")
            return candidate or None
        return None

    @staticmethod
    def _is_conversational_query(text: str) -> bool:
        normalized = text.strip().lower()
        if not normalized:
            return False

        patterns = [
            r"^你好[呀啊!！。.\s]*$",
            r"^您好[呀啊!！。.\s]*$",
            r"^hi[!！.\s]*$",
            r"^hello[!！.\s]*$",
            r"^hey[!！.\s]*$",
            r"你是谁",
            r"你叫什么",
            r"你可以为我做什么",
            r"你能做什么",
            r"有什么功能",
            r"怎么用",
            r"帮我介绍",
            r"help",
            r"what can you do",
        ]
        return any(re.search(pattern, normalized, re.IGNORECASE) for pattern in patterns)

    def plan(self, text: str, context: list[dict] | None = None) -> AgentPlan:
        logger.info("Planning agent command for text=%r", text)

        if self._is_conversational_query(text):
            logger.info("Detected conversational/meta query, returning answer without tool execution")
            return AgentPlan(
                tools=[],
                final_text="我可以帮你控制音乐播放，比如播放、暂停、切歌、调节播放，获取你的歌单，以及生成和保存推荐列表。你也可以直接告诉我你想听什么。",
            )

        if not self._use_glm:
            planned = self._rule_planner.plan(text)
            return AgentPlan(tools=planned.tools, final_text=planned.final_text)

        if self._glm_planner is not None:
            try:
                planned = self._glm_planner.plan(text, context=context)
                logger.info("GLM plan produced tools=%s final_text=%r", planned.tools, planned.final_text)
                return AgentPlan(tools=planned.tools, final_text=planned.final_text)
            except Exception as exc:
                logger.warning("GLM planner failed, trying Agnes fallback next. Error: %s", exc)

        if self._agnes_planner is not None:
            try:
                planned = self._agnes_planner.plan(text, context=context)
                logger.info("Agnes plan produced tools=%s final_text=%r", planned.tools, planned.final_text)
                return AgentPlan(tools=planned.tools, final_text=planned.final_text)
            except Exception as exc:
                logger.warning("Agnes planner failed, falling back to deterministic planner. Error: %s", exc)

        planned = self._rule_planner.plan(text)
        return AgentPlan(tools=planned.tools, final_text=planned.final_text)

    def ensure_tools_allowed(self, tools: list[str]) -> None:
        for tool in tools:
            if tool not in ALLOWED_TOOLS:
                raise AppError(
                    code="AGENT_TOOL_NOT_ALLOWED",
                    message=f"Tool is not allowed: {tool}",
                    status_code=400,
                )

    def _search_and_play_track(self, user_id: str, text: str) -> dict[str, Any]:
        query = self._extract_play_query(text)
        if not query:
            raise AppError(code="TRACK_QUERY_MISSING", message="Please provide a track name to play", status_code=400)
        access_token = get_valid_access_token(user_id)
        search = spotify_client.search_track(access_token, query, limit=1)
        items = (((search.get("tracks") or {}).get("items")) or [])
        if not items:
            raise AppError(code="TRACK_NOT_FOUND", message=f"No track found for query: {query}", status_code=404)
        first = items[0] if isinstance(items[0], dict) else {}
        uri = first.get("uri")
        if not isinstance(uri, str) or not uri:
            raise AppError(code="TRACK_URI_MISSING", message="Found track has no playable URI", status_code=502)
        step_result = music_service.control_playback("play", {"uris": [uri]}, user_id)
        track_name = first.get("name")
        artists = [artist.get("name") for artist in first.get("artists", []) if isinstance(artist, dict) and artist.get("name")]
        return {
            "track": {
                "id": first.get("id"),
                "uri": uri,
                "name": track_name,
                "artists": artists,
            },
            **step_result,
        }

    def execute(
        self,
        *,
        session_id: str,
        user_id: str,
        text: str,
        chat_repo: ChatHistoryRepository,
        recommendation_repo: RecommendationRepository,
    ) -> tuple[str, list[dict[str, Any]], dict[str, Any] | None]:
        # Load recent history as context for the planner
        history = chat_repo.list_by_session_id(session_id)
        context_messages = [
            {"role": m.role, "content": m.content}
            for m in history[-10:]  # last 10 messages for context
        ]

        plan = self.plan(text, context=context_messages)
        self.ensure_tools_allowed(plan.tools)
        logger.info("Executing agent plan tools=%s final_text=%r", plan.tools, plan.final_text)

        now = datetime.utcnow()
        chat_repo.add(ChatMessageRecord(session_id=session_id, role="user", content=text, created_at=now))

        events: list[dict[str, Any]] = []
        recommendation_payload: dict[str, Any] | None = None
        recommendation_saved = False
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
            elif tool == "search_and_play_track":
                step_result = self._search_and_play_track(user_id, text)
            elif tool == "get_user_playlists":
                step_result = music_service.get_playlists(user_id=user_id, limit=20, offset=0)
            elif tool == "generate_recommendations":
                recommendation_payload = recommendation_service.generate(user_id=user_id, prompt=text)
                step_result = recommendation_payload
            elif tool == "save_recommendation_set":
                if recommendation_payload is None:
                    recommendation_payload = recommendation_service.generate(user_id=user_id, prompt=text)
                created = recommendation_repo.add(
                    RecommendationSetRecord(
                        id=None,
                        user_id=user_id,
                        session_id=session_id,
                        recommendations_json=json.dumps(recommendation_payload, ensure_ascii=False),
                        created_at=datetime.utcnow(),
                    )
                )
                recommendation_saved = True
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

        if recommendation_payload is not None and not recommendation_saved:
            created = recommendation_repo.add(
                RecommendationSetRecord(
                    id=None,
                    user_id=user_id,
                    session_id=session_id,
                    recommendations_json=json.dumps(recommendation_payload, ensure_ascii=False),
                    created_at=datetime.utcnow(),
                )
            )
            events.append(
                {
                    "type": "agent.step",
                    "payload": {
                        "tool": "save_recommendation_set",
                        "result": {"recommendationSetId": created.id},
                    },
                }
            )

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
        return plan.final_text, events, recommendation_payload

    def build_companion_response(self, *, user_id: str, text: str) -> dict[str, Any]:
        recommendation_payload = recommendation_service.generate(user_id=user_id, prompt=text)
        tracks = recommendation_payload.get("tracks", []) if isinstance(recommendation_payload, dict) else []

        recs: list[dict[str, Any]] = []
        for track in tracks:
            if not isinstance(track, dict):
                continue
            recs.append(
                {
                    "track_id": track.get("id", ""),
                    "name": track.get("name", "今日推荐"),
                    "artist": track.get("artist", ""),
                }
            )

        companion = CompanionOrchestrator().build_reply(
            user_text=text,
            memory_snapshot={},
            recs=recs,
        )
        return {
            "empathy": companion.empathy,
            "reason": companion.reason,
            "actions": [action.model_dump() for action in companion.actions],
        }


agent_command_service = AgentCommandService()
