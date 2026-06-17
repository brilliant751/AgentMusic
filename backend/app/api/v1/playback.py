from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, model_validator

from app.core.errors import AppError
from app.modules.music.service import idempotency_store, music_service
from app.modules.realtime.manager import realtime_manager

from ._session import require_session

router = APIRouter(prefix="/playback", tags=["playback"])


class PlaybackControlRequest(BaseModel):
    action: Literal[
        "play",
        "pause",
        "next",
        "previous",
        "seek_position",
        "set_volume",
        "set_repeat_mode",
        "set_shuffle",
    ]
    idempotencyKey: str | None = Field(default=None, min_length=1, max_length=128)
    positionMs: int | None = Field(default=None, ge=0)
    volumePercent: int | None = Field(default=None, ge=0, le=100)
    repeatMode: Literal["off", "track", "context"] | None = None
    shuffle: bool | None = None
    contextUri: str | None = Field(default=None, min_length=1, max_length=256)
    offsetUri: str | None = Field(default=None, min_length=1, max_length=256)
    uris: list[str] | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def validate_action_params(self) -> "PlaybackControlRequest":
        action_requires: dict[str, tuple[str, Any]] = {
            "seek_position": ("positionMs", self.positionMs),
            "set_volume": ("volumePercent", self.volumePercent),
            "set_repeat_mode": ("repeatMode", self.repeatMode),
            "set_shuffle": ("shuffle", self.shuffle),
        }
        if self.action in action_requires:
            field_name, value = action_requires[self.action]
            if value is None:
                raise AppError(
                    code="INVALID_PLAYBACK_PARAMS",
                    message=f"{field_name} is required for action {self.action}",
                    status_code=400,
                )
        return self


@router.get("/state")
def get_playback_state(request: Request) -> dict[str, Any]:
    session = require_session(request)
    return music_service.get_playback_state(session.user_id)


@router.post("/control")
async def control_playback(payload: PlaybackControlRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    params = payload.model_dump(exclude_none=True)
    action = params.pop("action")
    idempotency_key = params.pop("idempotencyKey", None)
    fingerprint = f"action:{action}|params:{sorted(params.items())}"

    result = idempotency_store.execute(
        "POST:/api/v1/playback/control",
        idempotency_key,
        fingerprint,
        music_service.control_playback,
        action,
        params,
        session.user_id,
    )
    await realtime_manager.publish("playback", {"type": "playback.updated", "payload": result.get("playback", {})})
    return result
