from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import SpotifyTokenModel


@dataclass(frozen=True)
class SpotifyTokenRecord:
    user_id: str
    access_token: str
    refresh_token: str
    expires_at: datetime
    scope: str | None


class SpotifyTokenRepository(Protocol):
    def upsert(self, record: SpotifyTokenRecord) -> SpotifyTokenRecord: ...

    def get_by_user_id(self, user_id: str) -> SpotifyTokenRecord | None: ...


class SQLiteSpotifyTokenRepository(SpotifyTokenRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def upsert(self, record: SpotifyTokenRecord) -> SpotifyTokenRecord:
        model = SpotifyTokenModel(
            user_id=record.user_id,
            access_token=record.access_token,
            refresh_token=record.refresh_token,
            expires_at=record.expires_at,
            scope=record.scope,
            updated_at=datetime.utcnow(),
        )
        self._db.add(model)

        try:
            self._db.commit()
            self._db.refresh(model)
            return self._to_record(model)
        except IntegrityError:
            self._db.rollback()

        stmt = select(SpotifyTokenModel).where(SpotifyTokenModel.user_id == record.user_id)
        existing = self._db.execute(stmt).scalar_one()
        existing.access_token = record.access_token
        existing.refresh_token = record.refresh_token
        existing.expires_at = record.expires_at
        existing.scope = record.scope
        existing.updated_at = datetime.utcnow()

        try:
            self._db.commit()
        except SQLAlchemyError:
            self._db.rollback()
            raise
        self._db.refresh(existing)
        return self._to_record(existing)

    def get_by_user_id(self, user_id: str) -> SpotifyTokenRecord | None:
        stmt = select(SpotifyTokenModel).where(SpotifyTokenModel.user_id == user_id)
        model = self._db.execute(stmt).scalar_one_or_none()
        if model is None:
            return None
        return self._to_record(model)

    @staticmethod
    def _to_record(model: SpotifyTokenModel) -> SpotifyTokenRecord:
        return SpotifyTokenRecord(
            user_id=model.user_id,
            access_token=model.access_token,
            refresh_token=model.refresh_token,
            expires_at=model.expires_at,
            scope=model.scope,
        )
