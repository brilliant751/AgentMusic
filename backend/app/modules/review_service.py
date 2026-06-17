from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.mood_log_repository import SQLiteMoodLogRepository
from app.repositories.recommendation_repository import SQLiteRecommendationRepository

logger = logging.getLogger(__name__)


class ReviewService:
    def get_daily(self, db: Session, user_id: str) -> dict[str, Any]:
        mood_repo = SQLiteMoodLogRepository(db)
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow = today + timedelta(days=1)
        logs_today = mood_repo.list_by_user_id(user_id, today, tomorrow)

        timeline = []
        mood_counts: dict[str, int] = {}
        for log in logs_today:
            hour = log.created_at.hour
            timeline.append({
                "hour": hour,
                "mood": log.mood_label or "unknown",
                "energy": log.energy_level or 5,
            })
            if log.mood_label:
                mood_counts[log.mood_label] = mood_counts.get(log.mood_label, 0) + 1

        primary_mood = max(mood_counts, key=mood_counts.get) if mood_counts else "unknown"

        return {
            "date": today.strftime("%Y-%m-%d"),
            "mood_timeline": timeline,
            "primary_mood": primary_mood,
        }

    def get_weekly(self, db: Session, user_id: str) -> dict[str, Any]:
        mood_repo = SQLiteMoodLogRepository(db)
        rec_repo = SQLiteRecommendationRepository(db)

        # Energy curve from aggregated moods
        energy_curve = mood_repo.aggregate_moods_by_day(user_id, days=7)

        # Top tracks from recent recommendations
        recs = rec_repo.list_by_user_id(user_id)
        top_tracks = self._compute_top_tracks(recs)

        # Best recommendation (most recent one with tracks)
        best_rec = None
        for rec in recs:
            try:
                payload = json.loads(rec.recommendations_json) if hasattr(rec, "recommendations_json") else {}
                tracks = payload.get("tracks", []) if isinstance(payload, dict) else []
                if tracks:
                    best_rec = {
                        "date": rec.created_at.strftime("%Y-%m-%d") if hasattr(rec, "created_at") else "",
                        "track": tracks[0],
                    }
                    break
            except (json.JSONDecodeError, AttributeError):
                continue

        week_ago = datetime.utcnow() - timedelta(days=7)

        return {
            "week_start": week_ago.strftime("%Y-%m-%d"),
            "week_end": datetime.utcnow().strftime("%Y-%m-%d"),
            "energy_curve": energy_curve,
            "top_tracks": top_tracks[:3],
            "best_recommendation": best_rec,
            "ai_summary": "这周你的听歌情绪整体平稳，周二和周五有能量小高峰。",
        }

    @staticmethod
    def _compute_top_tracks(recs: list) -> list[dict[str, Any]]:
        track_counts: dict[str, dict] = {}
        for rec in recs:
            try:
                payload = json.loads(rec.recommendations_json) if hasattr(rec, "recommendations_json") else {}
                tracks = payload.get("tracks", []) if isinstance(payload, dict) else []
                for track in tracks:
                    tid = track.get("id")
                    if not tid:
                        continue
                    key = str(tid)
                    if key not in track_counts:
                        track_counts[key] = {
                            "name": track.get("name", "Unknown"),
                            "artist": track.get("artist", ""),
                            "play_count": 0,
                        }
                    track_counts[key]["play_count"] += 1
            except (json.JSONDecodeError, AttributeError):
                continue
        sorted_tracks = sorted(track_counts.values(), key=lambda x: x["play_count"], reverse=True)
        return sorted_tracks


review_service = ReviewService()
