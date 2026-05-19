import logging
import os
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from app.core.logging import clear_request_id, configure_logging, set_request_id

configure_logging()
logger = logging.getLogger(__name__)


def _load_local_env_file() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        return

    load_dotenv(env_path, override=False)


_load_local_env_file()

from app.api.v1 import router as api_v1_router
from app.api.v1.ws import router as ws_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.db.models import Base
from app.db.session import create_sqlite_engine

app = FastAPI()


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [item.strip() for item in raw.split(",") if item.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load centralized config once at startup.
settings = get_settings()
logger.info("Config loaded (DATABASE_URL + SPOTIFY_*/GLM_*/SESSION_* envs)")

engine = create_sqlite_engine(settings.database_url)
Base.metadata.create_all(bind=engine)
logger.info("Database schema ensured")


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
