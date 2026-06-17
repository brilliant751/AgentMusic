from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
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
    negative_preferences_json: str = "[]"


class UserPreferenceRepository(Protocol):
    def upsert(self, record: UserPreferenceRecord) -> UserPreferenceRecord: ...

    def get_by_user_id(self, user_id: str) -> UserPreferenceRecord | None: ...

    def upsert_user_memory(self, user_id: str, payload: dict) -> None: ...

    def get_user_memory(self, user_id: str) -> dict: ...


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

    def upsert_user_memory(self, user_id: str, payload: dict) -> None:
        existing = self.get_by_user_id(user_id)
        seed_artists = payload.get("seed_artists", [])
        seed_genres = payload.get("seed_genres", payload.get("languages", []))
        mood = payload.get("mood")

        if not isinstance(seed_artists, list):
            seed_artists = []
        if not isinstance(seed_genres, list):
            seed_genres = []
        if mood is not None and not isinstance(mood, str):
            mood = None

        if existing is not None:
            if not payload.get("seed_artists") and payload.get("artists") and isinstance(payload["artists"], list):
                seed_artists = payload["artists"]
            if not payload.get("seed_genres") and not payload.get("languages"):
                seed_genres = json.loads(existing.seed_genres_json)
            if not payload.get("seed_artists") and not payload.get("artists"):
                seed_artists = json.loads(existing.seed_artists_json)
            if mood is None:
                mood = existing.mood

        record = UserPreferenceRecord(
            user_id=user_id,
            seed_artists_json=json.dumps(seed_artists, ensure_ascii=False),
            seed_genres_json=json.dumps(seed_genres, ensure_ascii=False),
            mood=mood,
        )
        self.upsert(record)

    def get_user_memory(self, user_id: str) -> dict:
        existing = self.get_by_user_id(user_id)
        if existing is None:
            return {}
        try:
            seed_artists = json.loads(existing.seed_artists_json)
        except json.JSONDecodeError:
            seed_artists = []
        try:
            seed_genres = json.loads(existing.seed_genres_json)
        except json.JSONDecodeError:
            seed_genres = []

        if not isinstance(seed_artists, list):
            seed_artists = []
        if not isinstance(seed_genres, list):
            seed_genres = []

        return {
            "seed_artists": seed_artists,
            "seed_genres": seed_genres,
            "mood": existing.mood,
        }

    @staticmethod
    def _to_record(model: UserPreferenceModel) -> UserPreferenceRecord:
        return UserPreferenceRecord(
            user_id=model.user_id,
            seed_artists_json=model.seed_artists_json,
            seed_genres_json=model.seed_genres_json,
            mood=model.mood,
            negative_preferences_json=model.negative_preferences_json,
        )
