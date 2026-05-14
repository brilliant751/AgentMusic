import logging
from uuid import uuid4

from fastapi import FastAPI, Request

from app.api.v1 import router as api_v1_router
from app.api.v1.ws import router as ws_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import clear_request_id, configure_logging, set_request_id

configure_logging()
logger = logging.getLogger(__name__)

app = FastAPI()

# Load centralized config once at startup.
settings = get_settings()
logger.info("Config loaded (DATABASE_URL + SPOTIFY_*/GLM_*/SESSION_* envs)")


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id") or str(uuid4())
    request.state.request_id = request_id
    set_request_id(request_id)
    try:
        response = await call_next(request)
    finally:
        clear_request_id()
    response.headers["X-Request-Id"] = request_id
    return response


register_exception_handlers(app)
app.include_router(api_v1_router)
app.include_router(ws_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
    }
