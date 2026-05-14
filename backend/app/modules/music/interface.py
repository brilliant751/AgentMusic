from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class MusicService(ABC):
    @abstractmethod
    def get_playback_state(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def control_playback(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def get_queue(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def add_queue_item(self, uri: str) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def remove_queue_item(self, queue_item_id: str) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def clear_queue(self) -> dict[str, Any]:
        raise NotImplementedError
