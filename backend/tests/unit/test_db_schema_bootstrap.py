from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy import create_engine


BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.main import ensure_recommendation_sets_user_id_column


def test_ensure_recommendation_sets_user_id_column_patches_legacy_table(tmp_path):
    db_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{db_path}", future=True)

    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE recommendation_sets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id VARCHAR(64),
                recommendations_json TEXT,
                created_at DATETIME
            )
            """
        )

    ensure_recommendation_sets_user_id_column(engine)

    with engine.connect() as conn:
        columns = conn.exec_driver_sql("PRAGMA table_info(recommendation_sets)").fetchall()
        indexes = conn.exec_driver_sql("PRAGMA index_list(recommendation_sets)").fetchall()

    column_names = {row[1] for row in columns}
    index_names = {row[1] for row in indexes}

    assert "user_id" in column_names
    assert "ix_recommendation_sets_user_id" in index_names
