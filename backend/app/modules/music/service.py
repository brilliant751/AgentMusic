from __future__ import annotations

import os
import time
from threading import Lock
from typing import Any

from app.core.errors import AppError

from .mock_adapter import MockMusicService
from .spotify_adapter import SpotifyMusicService


class IdempotencyStore:
    def __init__(self, ttl_seconds: int = 120) -> None:
        self._ttl_seconds = ttl_seconds
        self._store: dict[tuple[str, str], tuple[float, str, Any]] = {}
        self._lock = Lock()

    def _cleanup(self, now: float) -> None:
        expired = [key for key, (ts, _, _) in self._store.items() if now - ts > self._ttl_seconds]
        for key in expired:
            self._store.pop(key, None)

    def execute(self, scope: str, key: str | None, fingerprint: str, operation, *args, **kwargs):
        if not key:
            return operation(*args, **kwargs)

        now = time.time()
        scoped_key = (scope, key)
        with self._lock:
            self._cleanup(now)
            cached = self._store.get(scoped_key)
            if cached:
                _, cached_fingerprint, cached_result = cached
                if cached_fingerprint != fingerprint:
                    raise AppError(
                        code="IDEMPOTENCY_KEY_CONFLICT",
                        message="Idempotency key already used with different request payload",
                        status_code=409,
                    )
                return cached_result

            result = operation(*args, **kwargs)
            self._store[scoped_key] = (now, fingerprint, result)
            return result

    def reset(self) -> None:
        with self._lock:
            self._store = {}


provider = os.getenv("MUSIC_PROVIDER", "spotify").strip().lower()
if provider == "spotify":
    music_service = SpotifyMusicService()
else:
    music_service = MockMusicService()

idempotency_store = IdempotencyStore()
