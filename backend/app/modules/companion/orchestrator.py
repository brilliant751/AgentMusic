from __future__ import annotations

from .models import CompanionAction, CompanionReply


class CompanionOrchestrator:
    def __init__(self, chat_repo: object | None = None) -> None:
        self.chat_repo = chat_repo

    def build_reply(self, user_text: str, memory_snapshot: dict, recs: list[dict]) -> CompanionReply:
        top = recs[0] if recs else {"track_id": "", "name": "今日推荐", "artist": ""}
        return CompanionReply(
            empathy="我听到你现在需要更放松、低负担的音乐状态。",
            reason=f"先从《{top['name']}》开始，能量更平稳，适合当前节奏。",
            actions=[
                CompanionAction(type="play_track", label="立即播放", payload={"track_id": top["track_id"]}),
                CompanionAction(type="refine", label="再轻一点", payload={"hint": "lighter"}),
            ],
        )

    def record_turn(self, session_id: str, user_text: str, recs: list[dict]) -> None:
        if self.chat_repo is None:
            return

        payload = {
            "user_text": user_text,
            "response_summary": "companion_turn",
            "recommendation_trace": recs,
        }
        self.chat_repo.save_companion_turn(session_id, payload)
