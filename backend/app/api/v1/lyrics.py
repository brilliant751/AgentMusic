from __future__ import annotations

from typing import Any

from fastapi import APIRouter

router = APIRouter(prefix="/lyrics", tags=["lyrics"])


@router.get("/current")
def get_current_lyrics() -> dict[str, Any]:
    return {
        "lyrics": {
            "provider": "mock",
            "isAvailable": False,
            "track": {
                "id": None,
                "title": None,
                "artist": None,
            },
            "lines": [],
        }
    }
