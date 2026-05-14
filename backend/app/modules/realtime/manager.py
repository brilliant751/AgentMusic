from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

ALLOWED_EVENT_TYPES = {
    "playback.updated",
    "agent.step",
    "agent.final",
    "lyrics.line_changed",
    "system.error",
}


@dataclass
class ConnectionState:
    websocket: WebSocket
    channels: set[str] = field(default_factory=set)
    last_seen: float = field(default_factory=time.monotonic)


class RealtimeConnectionManager:
    def __init__(self, stale_timeout_seconds: int = 60) -> None:
        self._connections: dict[str, ConnectionState] = {}
        self._lock = asyncio.Lock()
        self._stale_timeout_seconds = stale_timeout_seconds

    async def connect(self, websocket: WebSocket) -> str:
        await websocket.accept()
        connection_id = str(uuid.uuid4())
        async with self._lock:
            self._connections[connection_id] = ConnectionState(websocket=websocket)
        return connection_id

    async def disconnect(self, connection_id: str) -> None:
        async with self._lock:
            self._connections.pop(connection_id, None)

    async def subscribe(self, connection_id: str, channels: list[str]) -> list[str]:
        normalized = {channel for channel in channels if isinstance(channel, str) and channel}
        async with self._lock:
            connection = self._connections.get(connection_id)
            if connection is None:
                return []
            connection.channels = normalized
            connection.last_seen = time.monotonic()
            return sorted(connection.channels)

    async def mark_alive(self, connection_id: str) -> None:
        async with self._lock:
            connection = self._connections.get(connection_id)
            if connection is not None:
                connection.last_seen = time.monotonic()

    async def publish(self, channel: str, event: dict[str, Any]) -> int:
        event_type = event.get("type")
        if event_type not in ALLOWED_EVENT_TYPES:
            raise ValueError(f"Unsupported event type: {event_type}")

        stale_ids = await self._collect_stale_connection_ids()
        await self._evict_connections(stale_ids)

        async with self._lock:
            targets = [
                (connection_id, state.websocket)
                for connection_id, state in self._connections.items()
                if channel in state.channels
            ]

        delivered = 0
        dead_ids: list[str] = []
        for connection_id, websocket in targets:
            try:
                await websocket.send_json(event)
                delivered += 1
            except Exception:
                dead_ids.append(connection_id)

        if dead_ids:
            await self._evict_connections(dead_ids)
        return delivered

    async def cleanup_stale_connections(self) -> int:
        stale_ids = await self._collect_stale_connection_ids()
        await self._evict_connections(stale_ids)
        return len(stale_ids)

    async def reset_for_tests(self) -> None:
        async with self._lock:
            to_close = [state.websocket for state in self._connections.values()]
            self._connections.clear()
        for websocket in to_close:
            with contextlib.suppress(Exception):
                await websocket.close()

    async def _collect_stale_connection_ids(self) -> list[str]:
        cutoff = time.monotonic() - self._stale_timeout_seconds
        async with self._lock:
            return [
                connection_id
                for connection_id, state in self._connections.items()
                if state.last_seen < cutoff
            ]

    async def _evict_connections(self, connection_ids: list[str]) -> None:
        if not connection_ids:
            return
        async with self._lock:
            to_close = [
                self._connections.pop(connection_id).websocket
                for connection_id in connection_ids
                if connection_id in self._connections
            ]
        for websocket in to_close:
            with contextlib.suppress(Exception):
                await websocket.close()


realtime_manager = RealtimeConnectionManager()
