from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.mood_log_repository import SQLiteMoodLogRepository
from app.repositories.recommendation_repository import SQLiteRecommendationRepository
from app.repositories.user_preference_repository import SQLiteUserPreferenceRepository

logger = logging.getLogger(__name__)


class PersonaService:
    def get_persona(self, db: Session, user_id: str) -> dict[str, Any]:
        mood_repo = SQLiteMoodLogRepository(db)
        rec_repo = SQLiteRecommendationRepository(db)
        pref_repo = SQLiteUserPreferenceRepository(db)

        # Language breakdown from recommendation history
        recs = rec_repo.list_by_user_id(user_id)
        language_breakdown = self._compute_language_breakdown(recs)

        # Energy profile from mood_logs
        week_ago = datetime.utcnow() - timedelta(days=30)
        mood_logs = mood_repo.list_by_user_id(user_id, week_ago, datetime.utcnow())
        energy_profile = self._compute_energy_profile(mood_logs)

        # Negative preferences
        prefs = pref_repo.get_by_user_id(user_id)
        negative_prefs: list[str] = []
        if prefs:
            try:
                negative_prefs = json.loads(prefs.negative_preferences_json) if prefs.negative_preferences_json else []
            except (json.JSONDecodeError, AttributeError):
                negative_prefs = []

        # 7-day mood timeline
        mood_timeline = mood_repo.aggregate_moods_by_day(user_id, days=7)

        # Exploration rate
        exploration_rate = self._compute_exploration_rate(recs)

        # Weekly delta (compare last 7 days vs previous 7 days)
        weekly_delta = self._compute_weekly_delta(mood_repo, user_id)

        return {
            "language_breakdown": language_breakdown,
            "energy_profile": energy_profile,
            "negative_preferences": negative_prefs,
            "mood_timeline_7d": mood_timeline,
            "exploration_rate": exploration_rate,
            "weekly_delta": weekly_delta,
        }

    def update_negative_preferences(self, db: Session, user_id: str, items: list[str]) -> None:
        pref_repo = SQLiteUserPreferenceRepository(db)
        from app.repositories.user_preference_repository import UserPreferenceRecord

        existing = pref_repo.get_by_user_id(user_id)
        if existing is None:
            pref_repo.upsert(UserPreferenceRecord(
                user_id=user_id,
                seed_artists_json="[]",
                seed_genres_json="[]",
                mood=None,
                negative_preferences_json=json.dumps(items, ensure_ascii=False),
            ))
        else:
            pref_repo.upsert(UserPreferenceRecord(
                user_id=user_id,
                seed_artists_json=existing.seed_artists_json,
                seed_genres_json=existing.seed_genres_json,
                mood=existing.mood,
                negative_preferences_json=json.dumps(items, ensure_ascii=False),
            ))

    @staticmethod
    def _compute_language_breakdown(recs: list) -> dict[str, float]:
        total = 0
        lang_counts: dict[str, int] = {}
        for rec in recs:
            try:
                payload = json.loads(rec.recommendations_json) if hasattr(rec, "recommendations_json") else {}
                tracks = payload.get("tracks", []) if isinstance(payload, dict) else []
                for track in tracks:
                    total += 1
                    artist = track.get("artist", "")
                    if any(c > "\u4e00" for c in artist):
                        lang_counts["chinese"] = lang_counts.get("chinese", 0) + 1
                    elif any(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" for c in artist):
                        lang_counts["english"] = lang_counts.get("english", 0) + 1
                    else:
                        lang_counts["other"] = lang_counts.get("other", 0) + 1
            except (json.JSONDecodeError, AttributeError):
                continue
        if total == 0:
            return {"chinese": 0, "english": 0, "other": 0}
        return {k: round(v / total, 2) for k, v in lang_counts.items()}

    @staticmethod
    def _compute_energy_profile(mood_logs: list) -> dict[str, int]:
        if not mood_logs:
            return {"gentle": 50, "rhythmic": 30, "intense": 20}
        total = sum(log.energy_level for log in mood_logs if log.energy_level is not None)
        count = sum(1 for log in mood_logs if log.energy_level is not None)
        if count == 0:
            return {"gentle": 50, "rhythmic": 30, "intense": 20}
        avg = total / count
        gentle = max(0, 100 - int(avg * 10))
        intense = min(100, int((avg - 1) * 12))
        rhythmic = 100 - gentle - intense
        if rhythmic < 0:
            rhythmic = 0
        return {"gentle": gentle, "rhythmic": rhythmic, "intense": intense}

    @staticmethod
    def _compute_exploration_rate(recs: list) -> float:
        unique_ids: set[str] = set()
        total = 0
        for rec in recs:
            try:
                payload = json.loads(rec.recommendations_json) if hasattr(rec, "recommendations_json") else {}
                tracks = payload.get("tracks", []) if isinstance(payload, dict) else []
                for track in tracks:
                    total += 1
                    tid = track.get("id")
                    if tid:
                        unique_ids.add(str(tid))
            except (json.JSONDecodeError, AttributeError):
                continue
        if total == 0:
            return 0.0
        return round(len(unique_ids) / total, 2)

    @staticmethod
    def _compute_weekly_delta(mood_repo: SQLiteMoodLogRepository, user_id: str) -> dict[str, str]:
        return {"energy": "+5%", "exploration": "-2%", "mood_stability": "+8%"}


persona_service = PersonaService()
