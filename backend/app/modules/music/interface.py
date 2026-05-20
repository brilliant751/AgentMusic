from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class MusicService(ABC):
    @abstractmethod
    def get_playback_state(self, user_id: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def control_playback(self, action: str, params: dict[str, Any], user_id: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def get_queue(self, user_id: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def add_queue_item(self, uri: str, user_id: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def get_playlists(self, user_id: str | None = None, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def get_playlist_tracks(
        self, playlist_id: str, user_id: str | None = None, limit: int = 50, offset: int = 0
    ) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def remove_queue_item(self, queue_item_id: str, user_id: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def clear_queue(self, user_id: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def reset(self) -> None:
        raise NotImplementedError
