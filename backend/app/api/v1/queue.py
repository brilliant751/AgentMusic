from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from app.modules.music.service import idempotency_store, music_service

from ._session import require_session

router = APIRouter(prefix="/queue", tags=["queue"])


class QueueAddItemRequest(BaseModel):
    uri: str = Field(min_length=1, max_length=256)
    idempotencyKey: str | None = Field(default=None, min_length=1, max_length=128)


class QueueClearRequest(BaseModel):
    idempotencyKey: str | None = Field(default=None, min_length=1, max_length=128)


@router.get("")
def get_queue(request: Request) -> dict[str, Any]:
    session = require_session(request)
    return music_service.get_queue(session.user_id)


@router.post("/items")
def add_queue_item(payload: QueueAddItemRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    return idempotency_store.execute(
        "POST:/api/v1/queue/items",
        payload.idempotencyKey,
        f"uri:{payload.uri}",
        music_service.add_queue_item,
        payload.uri,
        session.user_id,
    )


@router.delete("/items/{queue_item_id}")
def remove_queue_item(
    queue_item_id: str,
    request: Request,
    idempotencyKey: str | None = Query(default=None, min_length=1, max_length=128),
) -> dict[str, Any]:
    session = require_session(request)
    return idempotency_store.execute(
        "DELETE:/api/v1/queue/items/{queue_item_id}",
        idempotencyKey,
        f"queueItemId:{queue_item_id}",
        music_service.remove_queue_item,
        queue_item_id,
        session.user_id,
    )


@router.delete("/items")
def clear_queue(payload: QueueClearRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    return idempotency_store.execute(
        "DELETE:/api/v1/queue/items",
        payload.idempotencyKey,
        "clear:true",
        music_service.clear_queue,
        session.user_id,
    )
