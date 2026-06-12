from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base, MoodLogModel
from app.repositories.mood_log_repository import MoodLogRecord, MoodLogRepository, SQLiteMoodLogRepository


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        yield session


def test_add_mood_log(db_session: Session) -> None:
    repo = SQLiteMoodLogRepository(db_session)
    record = MoodLogRecord(
        id=None,
        user_id="user1",
        session_id="sess1",
        mood_label="relaxed",
        energy_level=6,
        scene_id="focus",
        source="scene",
        created_at=datetime.utcnow(),
    )
    created = repo.add(record)
    assert created.id is not None
    assert created.user_id == "user1"
    assert created.mood_label == "relaxed"
    assert created.energy_level == 6
    assert created.source == "scene"


def test_list_by_user_id_and_date_range(db_session: Session) -> None:
    repo = SQLiteMoodLogRepository(db_session)
    now = datetime.utcnow()
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s1", mood_label="happy", energy_level=8, scene_id=None, source="agent", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s2", mood_label="sad", energy_level=3, scene_id=None, source="companion", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u2", session_id="s3", mood_label="angry", energy_level=9, scene_id=None, source="scene", created_at=now))

    from_dt = datetime(2020, 1, 1)
    to_dt = datetime(2030, 1, 1)
    logs = repo.list_by_user_id("u1", from_dt, to_dt)
    assert len(logs) == 2
    assert all(log.user_id == "u1" for log in logs)

    logs_u2 = repo.list_by_user_id("u2", from_dt, to_dt)
    assert len(logs_u2) == 1


def test_aggregate_moods_by_day(db_session: Session) -> None:
    repo = SQLiteMoodLogRepository(db_session)
    now = datetime.utcnow()
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s1", mood_label="happy", energy_level=8, scene_id=None, source="agent", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s2", mood_label="happy", energy_level=7, scene_id=None, source="scene", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s3", mood_label="sad", energy_level=3, scene_id=None, source="companion", created_at=now))

    agg = repo.aggregate_moods_by_day("u1", days=7)
    assert len(agg) == 1
    day = agg[0]
    assert "date" in day
    assert day["primary_mood"] == "happy"
    assert day["energy_avg"] == pytest.approx(6.0, abs=0.5)
