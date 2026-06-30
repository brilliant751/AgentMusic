from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.errors import AppError
from app.modules.agent.service import AgentCommandService, AgentPlan


def test_agent_service_treats_greetings_and_identity_as_conversational(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_PROVIDER", "rule")
    service = AgentCommandService()

    greeting_plan = service.plan("你好")
    identity_plan = service.plan("你是谁")

    assert greeting_plan.tools == []
    assert "我可以帮你控制音乐播放" in greeting_plan.final_text
    assert identity_plan.tools == []
    assert "我可以帮你控制音乐播放" in identity_plan.final_text


def test_agent_service_falls_back_to_rule_planner_when_glm_json_parse_fails(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_PROVIDER", "rule")
    service = AgentCommandService()
    service._use_glm = True

    class BrokenPlanner:
        def plan(self, text: str, context: list[dict] | None = None) -> AgentPlan:
            raise AppError(
                code="AGENT_PLAN_PARSE_FAILED",
                message="GLM plan parse failed: final_text invalid",
                status_code=502,
            )

    service._glm_planner = BrokenPlanner()

    plan = service.plan("下一首")

    assert plan.tools == ["next_track"]
    assert plan.final_text == "已切换到下一首。"


def test_agent_service_preserves_parse_failure_when_rule_fallback_cannot_understand(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_PROVIDER", "rule")
    service = AgentCommandService()
    service._use_glm = True

    class BrokenPlanner:
        def plan(self, text: str, context: list[dict] | None = None) -> AgentPlan:
            raise AppError(
                code="AGENT_PLAN_PARSE_FAILED",
                message="GLM plan parse failed: empty model response",
                status_code=502,
            )

    service._glm_planner = BrokenPlanner()

    with pytest.raises(AppError) as exc_info:
        service.plan("帮我打开天气")

    assert exc_info.value.code == "AGENT_COMMAND_NOT_UNDERSTOOD"


def test_agent_service_tries_agnes_after_glm_failure_before_rule_fallback(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_PROVIDER", "rule")
    service = AgentCommandService()
    service._use_glm = True

    class BrokenGLMPlanner:
        def plan(self, text: str, context: list[dict] | None = None) -> AgentPlan:
            raise AppError(
                code="AGENT_PLAN_PARSE_FAILED",
                message="GLM plan parse failed: invalid json",
                status_code=502,
            )

    class AgnesPlanner:
        def plan(self, text: str, context: list[dict] | None = None) -> AgentPlan:
            return AgentPlan(
                tools=["previous_track"],
                final_text="Agnes 已为你切换到上一首。",
            )

    service._glm_planner = BrokenGLMPlanner()
    service._agnes_planner = AgnesPlanner()

    plan = service.plan("上一首")

    assert plan.tools == ["previous_track"]
    assert plan.final_text == "Agnes 已为你切换到上一首。"


def test_agent_service_falls_back_to_rule_when_glm_parse_fails_and_optional_planners_are_broken(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_PROVIDER", "rule")
    service = AgentCommandService()
    service._use_glm = True

    class BrokenPlanner:
        def plan(self, text: str, context: list[dict] | None = None) -> AgentPlan:
            raise AppError(
                code="AGENT_PLAN_PARSE_FAILED",
                message="planner failed",
                status_code=502,
            )

    service._glm_planner = BrokenPlanner()
    service._agnes_planner = BrokenPlanner()

    plan = service.plan("下一首")

    assert plan.tools == ["next_track"]
    assert plan.final_text == "已切换到下一首。"
