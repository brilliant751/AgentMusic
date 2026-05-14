from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import RecommendationSetModel


@dataclass(frozen=True)
class RecommendationSetRecord:
    session_id: str
    recommendations_json: str
    created_at: datetime


class RecommendationRepository(Protocol):
    def add(self, record: RecommendationSetRecord) -> RecommendationSetRecord: ...

    def list_by_session_id(self, session_id: str) -> list[RecommendationSetRecord]: ...


class SQLiteRecommendationRepository(RecommendationRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, record: RecommendationSetRecord) -> RecommendationSetRecord:
        model = RecommendationSetModel(
            session_id=record.session_id,
            recommendations_json=record.recommendations_json,
            created_at=record.created_at,
        )
        self._db.add(model)
        try:
            self._db.commit()
        except SQLAlchemyError:
            self._db.rollback()
            raise
        return self._to_record(model)

    def list_by_session_id(self, session_id: str) -> list[RecommendationSetRecord]:
        stmt = (
            select(RecommendationSetModel)
            .where(RecommendationSetModel.session_id == session_id)
            .order_by(RecommendationSetModel.created_at.asc(), RecommendationSetModel.id.asc())
        )
        return [self._to_record(m) for m in self._db.execute(stmt).scalars().all()]

    @staticmethod
    def _to_record(model: RecommendationSetModel) -> RecommendationSetRecord:
        return RecommendationSetRecord(
            session_id=model.session_id,
            recommendations_json=model.recommendations_json,
            created_at=model.created_at,
        )
