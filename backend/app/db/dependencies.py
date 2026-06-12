from __future__ import annotations

import os
from typing import Generator

from sqlalchemy.orm import Session

from app.db.session import create_session_factory

# Global session factory, set once at startup.
_session_factory = None  # type: ignore


def init_session_factory(database_url: str) -> None:
    global _session_factory
    _session_factory = create_session_factory(database_url)


def get_session_factory():
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """Return a DB session from DATABASE_URL env var, or the global factory, or default."""
    url = os.getenv("DATABASE_URL")
    if url is not None:
        factory = create_session_factory(url)
    elif _session_factory is not None:
        factory = _session_factory
    else:
        factory = create_session_factory("sqlite:///./agentmusic.db")
    with factory() as session:
        yield session
