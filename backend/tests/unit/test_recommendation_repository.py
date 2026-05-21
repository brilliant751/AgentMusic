from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.db.init_db import init_db
from app.db.session import create_session_factory
from app.repositories.recommendation_repository import RecommendationSetRecord, SQLiteRecommendationRepository


def test_recommendation_repository_list_by_user_id_filters_and_orders_desc(tmp_path) -> None:
    db_path = tmp_path / "test_recommendation_repository.db"
    database_url = f"sqlite:///{db_path}"

    init_db(database_url)
    session_factory = create_session_factory(database_url)

    with session_factory() as db:
        repo = SQLiteRecommendationRepository(db)

        first = repo.add(
            RecommendationSetRecord(
                id=None,
                session_id="session-1",
                user_id="user-1",
                recommendations_json='[{"name":"first"}]',
                created_at=datetime(2026, 1, 1, 10, 0, 0),
            )
        )
        second = repo.add(
            RecommendationSetRecord(
                id=None,
                session_id="session-2",
                user_id="user-1",
                recommendations_json='[{"name":"second"}]',
                created_at=datetime(2026, 1, 1, 11, 0, 0),
            )
        )
        repo.add(
            RecommendationSetRecord(
                id=None,
                session_id="session-3",
                user_id="user-2",
                recommendations_json='[{"name":"other-user"}]',
                created_at=datetime(2026, 1, 1, 12, 0, 0),
            )
        )

        records = repo.list_by_user_id("user-1")

    assert [record.id for record in records] == [second.id, first.id]
    assert all(record.user_id == "user-1" for record in records)


def test_recommendation_repository_get_by_id_and_user_id_enforces_ownership(tmp_path) -> None:
    db_path = tmp_path / "test_recommendation_repository_lookup.db"
    database_url = f"sqlite:///{db_path}"

    init_db(database_url)
    session_factory = create_session_factory(database_url)

    with session_factory() as db:
        repo = SQLiteRecommendationRepository(db)

        owned = repo.add(
            RecommendationSetRecord(
                id=None,
                session_id="session-1",
                user_id="owner-user",
                recommendations_json='[{"name":"owned"}]',
                created_at=datetime(2026, 1, 1, 10, 0, 0),
            )
        )

        found = repo.get_by_id_and_user_id(owned.id or -1, "owner-user")
        not_found = repo.get_by_id_and_user_id(owned.id or -1, "another-user")

    assert found is not None
    assert found.id == owned.id
    assert found.user_id == "owner-user"
    assert not_found is None
