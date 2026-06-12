from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import MoodLogModel


@dataclass(frozen=True)
class MoodLogRecord:
    id: int | None
    user_id: str
    session_id: str
    mood_label: str | None
    energy_level: int | None
    scene_id: str | None
    source: str
    created_at: datetime


class MoodLogRepository(Protocol):
    def add(self, record: MoodLogRecord) -> MoodLogRecord: ...

    def list_by_user_id(self, user_id: str, from_dt: datetime, to_dt: datetime) -> list[MoodLogRecord]: ...

    def aggregate_moods_by_day(self, user_id: str, days: int) -> list[dict]: ...


class SQLiteMoodLogRepository(MoodLogRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, record: MoodLogRecord) -> MoodLogRecord:
        model = MoodLogModel(
            user_id=record.user_id,
            session_id=record.session_id,
            mood_label=record.mood_label,
            energy_level=record.energy_level,
            scene_id=record.scene_id,
            source=record.source,
            created_at=record.created_at,
        )
        self._db.add(model)
        self._db.commit()
        self._db.refresh(model)
        return self._to_record(model)

    def list_by_user_id(self, user_id: str, from_dt: datetime, to_dt: datetime) -> list[MoodLogRecord]:
        stmt = (
            select(MoodLogModel)
            .where(
                MoodLogModel.user_id == user_id,
                MoodLogModel.created_at >= from_dt,
                MoodLogModel.created_at <= to_dt,
            )
            .order_by(MoodLogModel.created_at.asc())
        )
        return [self._to_record(m) for m in self._db.execute(stmt).scalars().all()]

    def aggregate_moods_by_day(self, user_id: str, days: int) -> list[dict]:
        from datetime import timedelta

        cutoff = datetime.utcnow() - timedelta(days=days)

        # Get daily mood counts
        mood_stmt = (
            select(
                func.date(MoodLogModel.created_at).label("date"),
                MoodLogModel.mood_label,
                func.count(MoodLogModel.id).label("cnt"),
            )
            .where(
                MoodLogModel.user_id == user_id,
                MoodLogModel.created_at >= cutoff,
            )
            .group_by(func.date(MoodLogModel.created_at), MoodLogModel.mood_label)
            .order_by(func.date(MoodLogModel.created_at).asc())
        )
        mood_rows = self._db.execute(mood_stmt).all()

        # Get daily energy average (one row per day)
        energy_stmt = (
            select(
                func.date(MoodLogModel.created_at).label("date"),
                func.avg(MoodLogModel.energy_level).label("energy_avg"),
            )
            .where(
                MoodLogModel.user_id == user_id,
                MoodLogModel.created_at >= cutoff,
                MoodLogModel.energy_level != None,
            )
            .group_by(func.date(MoodLogModel.created_at))
            .order_by(func.date(MoodLogModel.created_at).asc())
        )
        energy_rows = {
            str(r.date): round(float(r.energy_avg), 1)
            for r in self._db.execute(energy_stmt).all()
            if r.energy_avg is not None
        }

        # Merge: group moods by date, pick primary mood
        by_date: dict[str, list[dict]] = defaultdict(list)
        for row in mood_rows:
            by_date[str(row.date)].append({
                "mood_label": row.mood_label,
                "cnt": row.cnt,
            })

        result = []
        for date_str in sorted(by_date.keys()):
            moods = sorted(by_date[date_str], key=lambda x: x["cnt"], reverse=True)
            result.append({
                "date": date_str,
                "primary_mood": moods[0]["mood_label"] if moods[0]["mood_label"] else "unknown",
                "energy_avg": energy_rows.get(date_str, 0),
                "moods": moods,
            })
        return result

    @staticmethod
    def _to_record(model: MoodLogModel) -> MoodLogRecord:
        return MoodLogRecord(
            id=model.id,
            user_id=model.user_id,
            session_id=model.session_id,
            mood_label=model.mood_label,
            energy_level=model.energy_level,
            scene_id=model.scene_id,
            source=model.source,
            created_at=model.created_at,
        )
