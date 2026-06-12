from __future__ import annotations

from typing import Generator

from sqlalchemy.orm import Session

from app.db.session import create_session_factory

# Global session factory, set once at startup.
_session_factory = None  # type: ignore


def init_session_factory(database_url: str) -> None:
    global _session_factory
    _session_factory = create_session_factory(database_url)


def get_db() -> Generator[Session, None, None]:
    if _session_factory is None:
        raise RuntimeError("Session factory not initialized")
    with _session_factory() as session:
        yield session
