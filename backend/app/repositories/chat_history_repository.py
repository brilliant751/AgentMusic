from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import ChatHistoryModel


@dataclass(frozen=True)
class ChatMessageRecord:
    session_id: str
    role: str
    content: str
    created_at: datetime


class ChatHistoryRepository(Protocol):
    def add(self, record: ChatMessageRecord) -> ChatMessageRecord: ...

    def list_by_session_id(self, session_id: str) -> list[ChatMessageRecord]: ...


class SQLiteChatHistoryRepository(ChatHistoryRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, record: ChatMessageRecord) -> ChatMessageRecord:
        model = ChatHistoryModel(
            session_id=record.session_id,
            role=record.role,
            content=record.content,
            created_at=record.created_at,
        )
        self._db.add(model)
        try:
            self._db.commit()
        except SQLAlchemyError:
            self._db.rollback()
            raise
        return self._to_record(model)

    def list_by_session_id(self, session_id: str) -> list[ChatMessageRecord]:
        stmt = (
            select(ChatHistoryModel)
            .where(ChatHistoryModel.session_id == session_id)
            .order_by(ChatHistoryModel.created_at.asc(), ChatHistoryModel.id.asc())
        )
        return [self._to_record(m) for m in self._db.execute(stmt).scalars().all()]

    @staticmethod
    def _to_record(model: ChatHistoryModel) -> ChatMessageRecord:
        return ChatMessageRecord(
            session_id=model.session_id,
            role=model.role,
            content=model.content,
            created_at=model.created_at,
        )
