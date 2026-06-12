from __future__ import annotations

from fastapi import APIRouter
from fastapi import Request
from fastapi.responses import JSONResponse

from ._session import require_session
from .agent import router as agent_router
from .auth import router as auth_router
from .debug import router as debug_router
from .lyrics import router as lyrics_router
from .persona import router as persona_router
from .playback import router as playback_router
from .playlist_generator import router as playlist_generator_router
from .playlists import router as playlists_router
from .queue import router as queue_router
from .recommendations import router as recommendations_router
from .review import router as review_router
from .scene import router as scene_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(debug_router)
router.include_router(agent_router)
router.include_router(persona_router)
router.include_router(playback_router)
router.include_router(queue_router)
router.include_router(playlists_router)
router.include_router(playlist_generator_router)
router.include_router(recommendations_router)
router.include_router(review_router)
router.include_router(scene_router)
router.include_router(lyrics_router)


@router.get("/me")
def me(request: Request) -> JSONResponse:
    session = require_session(request)
    return JSONResponse(
        status_code=200,
        content={
            "auth": {"connected": True},
            "user": {"id": session.user_id},
        },
    )
