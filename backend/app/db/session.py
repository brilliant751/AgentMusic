from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def create_sqlite_engine(database_url: str = "sqlite:///./agentmusic.db") -> Engine:
    return create_engine(
        database_url,
        future=True,
        connect_args={"check_same_thread": False, "timeout": 30},
    )


def create_session_factory(database_url: str = "sqlite:///./agentmusic.db") -> sessionmaker[Session]:
    engine = create_sqlite_engine(database_url)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
