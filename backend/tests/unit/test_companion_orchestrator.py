from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.modules.companion.memory_service import MemoryService
from app.modules.companion.orchestrator import CompanionOrchestrator


class FakeChatRepo:
    def __init__(self) -> None:
        self.last_payload: dict | None = None
        self.last_session_id: str | None = None

    def save_companion_turn(self, session_id: str, payload: dict) -> None:
        self.last_session_id = session_id
        self.last_payload = payload


def test_companion_reply_has_three_sections() -> None:
    orchestrator = CompanionOrchestrator()
    reply = orchestrator.build_reply(
        user_text="今天很累，想听点轻一点的",
        memory_snapshot={"languages": ["zh"], "negative_artists": []},
        recs=[{"track_id": "1", "name": "Song A", "artist": "Artist A"}],
    )

    assert reply.empathy
    assert reply.reason
    assert len(reply.actions) > 0


def test_memory_conflict_prefers_current_instruction() -> None:
    service = MemoryService()
    memory = {
        "languages": ["en"],
        "negative_artists": ["Artist X"],
    }
    merged = service.merge_with_current_instruction(memory, {"language": "zh"})
    assert merged["language"] == "zh"


def test_orchestrator_writes_recommendation_trace() -> None:
    fake_repo = FakeChatRepo()
    orchestrator = CompanionOrchestrator(chat_repo=fake_repo)
    orchestrator.record_turn(
        session_id="s1",
        user_text="放松一点",
        recs=[{"track_id": "1", "name": "Song A"}],
    )

    assert fake_repo.last_session_id == "s1"
    assert fake_repo.last_payload is not None
    assert fake_repo.last_payload["recommendation_trace"][0]["track_id"] == "1"
