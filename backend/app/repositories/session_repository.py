from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import SessionModel


@dataclass(frozen=True)
class SessionRecord:
    id: str
    user_id: str
    started_at: datetime
    ended_at: datetime | None
    metadata_json: str


class SessionRepository(Protocol):
    def create(self, record: SessionRecord) -> SessionRecord: ...

    def get_by_id(self, session_id: str) -> SessionRecord | None: ...

    def list_by_user_id(self, user_id: str) -> list[SessionRecord]: ...


class SQLiteSessionRepository(SessionRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, record: SessionRecord) -> SessionRecord:
        model = SessionModel(
            id=record.id,
            user_id=record.user_id,
            started_at=record.started_at,
            ended_at=record.ended_at,
            metadata_json=record.metadata_json,
        )
        self._db.add(model)
        try:
            self._db.commit()
        except SQLAlchemyError:
            self._db.rollback()
            raise
        self._db.refresh(model)
        return self._to_record(model)

    def get_by_id(self, session_id: str) -> SessionRecord | None:
        model = self._db.get(SessionModel, session_id)
        if model is None:
            return None
        return self._to_record(model)

    def list_by_user_id(self, user_id: str) -> list[SessionRecord]:
        stmt = (
            select(SessionModel)
            .where(SessionModel.user_id == user_id)
            .order_by(SessionModel.started_at.desc())
        )
        return [self._to_record(m) for m in self._db.execute(stmt).scalars().all()]

    @staticmethod
    def _to_record(model: SessionModel) -> SessionRecord:
        return SessionRecord(
            id=model.id,
            user_id=model.user_id,
            started_at=model.started_at,
            ended_at=model.ended_at,
            metadata_json=model.metadata_json,
        )
