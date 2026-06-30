from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.config import Settings


def test_settings_collects_agnes_environment_variables(monkeypatch) -> None:
    monkeypatch.setenv("AGNES_BASE_URL", "https://agnes.example.com/v1")
    monkeypatch.setenv("AGNES_API_KEY", "test-agnes-key")
    monkeypatch.setenv("AGNES_MODEL", "agnes-chat")

    settings = Settings.from_env()

    assert settings.agnes == {
        "AGNES_BASE_URL": "https://agnes.example.com/v1",
        "AGNES_API_KEY": "test-agnes-key",
        "AGNES_MODEL": "agnes-chat",
    }
