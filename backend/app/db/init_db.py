from __future__ import annotations

import argparse

from app.db.models import Base
from app.db.session import create_sqlite_engine


def init_db(database_url: str = "sqlite:///./agentmusic.db") -> None:
    engine = create_sqlite_engine(database_url)
    Base.metadata.create_all(bind=engine)


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize SQLite tables")
    parser.add_argument(
        "--database-url",
        default="sqlite:///./agentmusic.db",
        help="SQLAlchemy database URL (default: sqlite:///./agentmusic.db)",
    )
    args = parser.parse_args()
    init_db(args.database_url)


if __name__ == "__main__":
    main()
