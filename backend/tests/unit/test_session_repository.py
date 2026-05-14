from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.init_db import init_db
from app.db.session import create_session_factory
from app.repositories.session_repository import SessionRecord, SQLiteSessionRepository


def test_session_repository_create_and_get(tmp_path) -> None:
    db_path = tmp_path / "test_agentmusic.db"
    database_url = f"sqlite:///{db_path}"

    init_db(database_url)
    session_factory = create_session_factory(database_url)

    with session_factory() as db:
        assert isinstance(db, Session)
        repo = SQLiteSessionRepository(db)
        created = repo.create(
            SessionRecord(
                id="session-1",
                user_id="user-1",
                started_at=datetime(2026, 1, 1, 12, 0, 0),
                ended_at=None,
                metadata_json='{"source":"unit-test"}',
            )
        )
        loaded = repo.get_by_id("session-1")

    assert created.id == "session-1"
    assert loaded is not None
    assert loaded.user_id == "user-1"
    assert loaded.metadata_json == '{"source":"unit-test"}'


def test_session_repository_recovers_after_integrity_error(tmp_path) -> None:
    db_path = tmp_path / "test_agentmusic_conflict.db"
    database_url = f"sqlite:///{db_path}"

    init_db(database_url)
    session_factory = create_session_factory(database_url)

    with session_factory() as db:
        repo = SQLiteSessionRepository(db)
        repo.create(
            SessionRecord(
                id="session-dup",
                user_id="user-1",
                started_at=datetime(2026, 1, 1, 12, 0, 0),
                ended_at=None,
                metadata_json='{"source":"first-write"}',
            )
        )

        with pytest.raises(IntegrityError):
            repo.create(
                SessionRecord(
                    id="session-dup",
                    user_id="user-2",
                    started_at=datetime(2026, 1, 1, 12, 30, 0),
                    ended_at=None,
                    metadata_json='{"source":"conflict-write"}',
                )
            )

        repo.create(
            SessionRecord(
                id="session-ok",
                user_id="user-3",
                started_at=datetime(2026, 1, 1, 13, 0, 0),
                ended_at=None,
                metadata_json='{"source":"post-rollback"}',
            )
        )
        loaded = repo.get_by_id("session-ok")

    assert loaded is not None
    assert loaded.user_id == "user-3"
    assert loaded.metadata_json == '{"source":"post-rollback"}'
