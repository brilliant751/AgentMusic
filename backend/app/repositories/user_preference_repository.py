from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import UserPreferenceModel


@dataclass(frozen=True)
class UserPreferenceRecord:
    user_id: str
    seed_artists_json: str
    seed_genres_json: str
    mood: str | None


class UserPreferenceRepository(Protocol):
    def upsert(self, record: UserPreferenceRecord) -> UserPreferenceRecord: ...

    def get_by_user_id(self, user_id: str) -> UserPreferenceRecord | None: ...


class SQLiteUserPreferenceRepository(UserPreferenceRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def upsert(self, record: UserPreferenceRecord) -> UserPreferenceRecord:
        model = UserPreferenceModel(
            user_id=record.user_id,
            seed_artists_json=record.seed_artists_json,
            seed_genres_json=record.seed_genres_json,
            mood=record.mood,
            updated_at=datetime.utcnow(),
        )
        self._db.add(model)

        try:
            self._db.commit()
            self._db.refresh(model)
            return self._to_record(model)
        except IntegrityError:
            self._db.rollback()

        stmt = select(UserPreferenceModel).where(UserPreferenceModel.user_id == record.user_id)
        existing = self._db.execute(stmt).scalar_one()
        existing.seed_artists_json = record.seed_artists_json
        existing.seed_genres_json = record.seed_genres_json
        existing.mood = record.mood
        existing.updated_at = datetime.utcnow()

        try:
            self._db.commit()
        except SQLAlchemyError:
            self._db.rollback()
            raise
        self._db.refresh(existing)
        return self._to_record(existing)

    def get_by_user_id(self, user_id: str) -> UserPreferenceRecord | None:
        stmt = select(UserPreferenceModel).where(UserPreferenceModel.user_id == user_id)
        model = self._db.execute(stmt).scalar_one_or_none()
        if model is None:
            return None
        return self._to_record(model)

    @staticmethod
    def _to_record(model: UserPreferenceModel) -> UserPreferenceRecord:
        return UserPreferenceRecord(
            user_id=model.user_id,
            seed_artists_json=model.seed_artists_json,
            seed_genres_json=model.seed_genres_json,
            mood=model.mood,
        )
