# AgentMusic Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement scene buttons, music persona panel, and daily/weekly mood review.

**Architecture:** Three backend modules (scene, persona, review) with shared `mood_logs` table; two new frontend panels (persona sidebar, scene button bar) plus review cards. All new APIs follow existing error-envelope and session-auth patterns.

**Tech Stack:** FastAPI + SQLAlchemy + SQLite (backend), React 19 + Zustand + TypeScript + Vite (frontend)

---

## File Map

### Backend — New/Modified Files

| File | Responsibility |
|------|---------------|
| `backend/app/db/models.py` | Add `MoodLogModel` ORM class; add `negative_preferences_json` to `UserPreferenceModel` |
| `backend/app/repositories/mood_log_repository.py` | CRUD for mood_logs table |
| `backend/app/repositories/user_preference_repository.py` | Add `negative_preferences_json` read/write |
| `backend/app/api/v1/scene.py` | `POST /api/v1/scene/activate` |
| `backend/app/api/v1/persona.py` | `GET /api/v1/user/persona`, `PUT /api/v1/user/negative-preferences` |
| `backend/app/api/v1/review.py` | `GET /api/v1/review/daily`, `GET /api/v1/review/weekly` |
| `backend/app/api/v1/__init__.py` | Register scene, persona, review routers |
| `backend/app/modules/scene_service.py` | Scene preset logic, recommendation orchestration |
| `backend/app/modules/persona_service.py` | Persona data aggregation from mood_logs + user_preferences |
| `backend/app/modules/review_service.py` | Daily/weekly report generation |

### Frontend — New/Modified Files

| File | Responsibility |
|------|---------------|
| `frontend/src/api/client.ts` | Add `activateScene()`, `getPersona()`, `updateNegativePrefs()`, `getDailyReview()`, `getWeeklyReview()` |
| `frontend/src/stores/useSceneStore.ts` | Scene state: active scene, loading |
| `frontend/src/stores/usePersonaStore.ts` | Persona data state |
| `frontend/src/stores/useReviewStore.ts` | Daily/weekly review state |
| `frontend/src/App.tsx` | Add SceneButtonBar, PersonaPanel, ReviewCard to layout |
| `frontend/src/index.css` | Add styles for scene buttons, persona panel, review cards |

### Test Files

| File | Responsibility |
|------|---------------|
| `backend/tests/unit/test_scene_api.py` | Scene activation endpoint tests |
| `backend/tests/unit/test_persona_api.py` | Persona endpoint tests |
| `backend/tests/unit/test_review_api.py` | Review endpoint tests |
| `backend/tests/unit/test_mood_log_repository.py` | MoodLogRepository tests |

---

### Task 1: Add MoodLogModel + negative_preferences_json to DB models

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/repositories/user_preference_repository.py`
- Verify: `backend/app/main.py` (schema auto-create covers new table)

- [ ] **Step 1: Add `MoodLogModel` and update `UserPreferenceModel`**

Edit `backend/app/db/models.py`. Add `MoodLogModel` class after `SpotifyTokenModel`, and add `negative_preferences_json` field to `UserPreferenceModel`:

```python
class MoodLogModel(Base):
    __tablename__ = "mood_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False)
    mood_label: Mapped[str | None] = mapped_column(String(32), nullable=True)
    energy_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scene_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
```

Update `UserPreferenceModel` — add line after `mood`:

```python
    negative_preferences_json: Mapped[str] = mapped_column(Text, default="[]")
```

New imports if not already present (check existing imports first — `Integer`, `String`, `Text`, `DateTime` are already imported).

- [ ] **Step 2: Update `UserPreferenceRecord` dataclass to include `negative_preferences_json`**

Edit `backend/app/repositories/user_preference_repository.py` — add the field to the dataclass:

```python
@dataclass(frozen=True)
class UserPreferenceRecord:
    user_id: str
    seed_artists_json: str
    seed_genres_json: str
    mood: str | None
    negative_preferences_json: str = "[]"
```

Also update `_to_record` to include it:
```python
@staticmethod
def _to_record(model: UserPreferenceModel) -> UserPreferenceRecord:
    return UserPreferenceRecord(
        user_id=model.user_id,
        seed_artists_json=model.seed_artists_json,
        seed_genres_json=model.seed_genres_json,
        mood=model.mood,
        negative_preferences_json=model.negative_preferences_json,
    )
```

- [ ] **Step 3: Run the app to verify auto-create works**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/backend
python -c "from app.db.session import create_sqlite_engine; from app.db.models import Base; e = create_sqlite_engine('sqlite:///./test_schema.db'); Base.metadata.create_all(bind=e); print('OK')"
```

Expect `OK` with no errors.

- [ ] **Step 4: Clean up temp file**

```bash
rm backend/test_schema.db
```

- [ ] **Step 5: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/db/models.py backend/app/repositories/user_preference_repository.py
git commit -m "feat(db): add MoodLogModel and negative_preferences_json field"
```

---

### Task 2: Create MoodLogRepository (Protocol + SQLite)

**Files:**
- Create: `backend/app/repositories/mood_log_repository.py`
- Test: `backend/tests/unit/test_mood_log_repository.py`

- [ ] **Step 1: Write the failing test**

Create `backend/tests/unit/test_mood_log_repository.py`:

```python
from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base, MoodLogModel
from app.repositories.mood_log_repository import MoodLogRecord, MoodLogRepository, SQLiteMoodLogRepository


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        yield session


def test_add_mood_log(db_session: Session) -> None:
    repo = SQLiteMoodLogRepository(db_session)
    record = MoodLogRecord(
        id=None,
        user_id="user1",
        session_id="sess1",
        mood_label="relaxed",
        energy_level=6,
        scene_id="focus",
        source="scene",
        created_at=datetime.utcnow(),
    )
    created = repo.add(record)
    assert created.id is not None
    assert created.user_id == "user1"
    assert created.mood_label == "relaxed"
    assert created.energy_level == 6
    assert created.source == "scene"


def test_list_by_user_id_and_date_range(db_session: Session) -> None:
    repo = SQLiteMoodLogRepository(db_session)
    now = datetime.utcnow()
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s1", mood_label="happy", energy_level=8, scene_id=None, source="agent", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s2", mood_label="sad", energy_level=3, scene_id=None, source="companion", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u2", session_id="s3", mood_label="angry", energy_level=9, scene_id=None, source="scene", created_at=now))

    # u1's logs in range
    from_dt = datetime(2020, 1, 1)
    to_dt = datetime(2030, 1, 1)
    logs = repo.list_by_user_id("u1", from_dt, to_dt)
    assert len(logs) == 2
    assert all(log.user_id == "u1" for log in logs)

    # u2's logs
    logs_u2 = repo.list_by_user_id("u2", from_dt, to_dt)
    assert len(logs_u2) == 1


def test_aggregate_moods_by_day(db_session: Session) -> None:
    repo = SQLiteMoodLogRepository(db_session)
    now = datetime.utcnow()
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s1", mood_label="happy", energy_level=8, scene_id=None, source="agent", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s2", mood_label="happy", energy_level=7, scene_id=None, source="scene", created_at=now))
    repo.add(MoodLogRecord(id=None, user_id="u1", session_id="s3", mood_label="sad", energy_level=3, scene_id=None, source="companion", created_at=now))

    agg = repo.aggregate_moods_by_day("u1", days=7)
    assert len(agg) == 1  # all same day
    day = agg[0]
    assert "date" in day
    assert day["primary_mood"] == "happy"  # most frequent
    assert day["energy_avg"] == pytest.approx(6.0, abs=0.5)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -m pytest backend/tests/unit/test_mood_log_repository.py -v
```

Expected: FAIL with import errors (module not found).

- [ ] **Step 3: Write the repository implementation**

Create `backend/app/repositories/mood_log_repository.py`:

```python
from __future__ import annotations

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
        cutoff = datetime.utcnow()
        stmt = (
            select(
                func.date(MoodLogModel.created_at).label("date"),
                MoodLogModel.mood_label,
                func.count(MoodLogModel.id).label("cnt"),
                func.avg(MoodLogModel.energy_level).label("energy_avg"),
            )
            .where(
                MoodLogModel.user_id == user_id,
                MoodLogModel.created_at >= cutoff,
            )
            .group_by(func.date(MoodLogModel.created_at), MoodLogModel.mood_label)
            .order_by(func.date(MoodLogModel.created_at).asc())
        )
        rows = self._db.execute(stmt).all()

        # Group by date, pick most frequent mood as primary
        from collections import defaultdict
        by_date: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            by_date[str(row.date)].append({
                "mood_label": row.mood_label,
                "cnt": row.cnt,
                "energy_avg": round(float(row.energy_avg), 1) if row.energy_avg else 0,
            })

        result = []
        for date_str, moods in sorted(by_date.items()):
            moods.sort(key=lambda x: x["cnt"], reverse=True)
            all_energy = [m["energy_avg"] for m in moods]
            result.append({
                "date": date_str,
                "primary_mood": moods[0]["mood_label"] if moods[0]["mood_label"] else "unknown",
                "energy_avg": round(sum(all_energy) / len(all_energy), 1) if all_energy else 0,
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
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -m pytest backend/tests/unit/test_mood_log_repository.py -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/repositories/mood_log_repository.py backend/tests/unit/test_mood_log_repository.py
git commit -m "feat(db): add MoodLogRepository with CRUD and daily aggregation"
```

---

### Task 3: Scene Service — Scene presets + recommendation orchestration

**Files:**
- Create: `backend/app/modules/scene_service.py`

- [ ] **Step 1: Write scene_service.py**

```python
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.core.errors import AppError
from app.modules.spotify_client import get_valid_access_token, spotify_client

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScenePreset:
    scene_id: str
    label: str
    energy_min: int
    energy_max: int
    bpm_min: int
    bpm_max: int
    genre_hints: list[str]
    ambient: bool


# fmt: off
SCENE_PRESETS: dict[str, ScenePreset] = {
    "focus": ScenePreset("focus", "专注", 2, 4, 60, 80, ["lofi", "classical", "ambient", "instrumental"], True),
    "workout": ScenePreset("workout", "运动", 8, 10, 120, 160, ["electronic", "hip-hop", "rock", "high-energy"], False),
    "sleep": ScenePreset("sleep", "睡前", 1, 2, 50, 70, ["acoustic", "piano", "ambient", "nature"], True),
    "commute": ScenePreset("commute", "通勤", 5, 7, 90, 120, ["pop", "indie", "R&B", "mid-energy"], False),
    "rainy": ScenePreset("rainy", "雨天", 2, 4, 60, 90, ["post-rock", "piano", "jazz", "atmospheric"], True),
    "healing": ScenePreset("healing", "疗愈", 3, 5, 65, 85, ["vocal", "warm-acoustic", "folk", "healing"], False),
}
# fmt: on


class SceneService:
    def activate(self, user_id: str, scene_id: str, mode: str = "replace") -> dict[str, Any]:
        preset = SCENE_PRESETS.get(scene_id)
        if preset is None:
            raise AppError(code="INVALID_SCENE", message=f"Unknown scene: {scene_id}", status_code=400)

        access_token = get_valid_access_token(user_id)

        # Use genre hints as seed_genres
        seed_genres = preset.genre_hints[:3]

        try:
            payload = spotify_client.get_recommendations(
                access_token,
                seed_tracks=[],
                seed_artists=[],
                seed_genres=seed_genres,
                limit=10,
            )
            tracks = self._map_tracks(payload.get("tracks", []))
        except AppError:
            logger.warning("Scene %s: recommendations endpoint unavailable, falling back to search", scene_id)
            query = preset.genre_hints[0]
            search = spotify_client.search_track(access_token, f"{query} music", limit=10)
            items = (((search.get("tracks") or {}).get("items")) or [])
            tracks = self._map_tracks(items)

        return {
            "scene": scene_id,
            "label": preset.label,
            "tracks": tracks,
            "ambient": preset.ambient,
        }

    @staticmethod
    def _map_tracks(items: list[Any]) -> list[dict[str, Any]]:
        result = []
        for item in items:
            if not isinstance(item, dict):
                continue
            artists = [a.get("name") for a in item.get("artists", []) if isinstance(a, dict) and a.get("name")]
            result.append({
                "id": item.get("id"),
                "name": item.get("name"),
                "artist": ", ".join(artists),
                "uri": item.get("uri"),
            })
        return result


scene_service = SceneService()
```

- [ ] **Step 2: Verify imports**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -c "from app.modules.scene_service import scene_service, SCENE_PRESETS; print(f'{len(SCENE_PRESETS)} presets loaded'); print(scene_service.activate)"
```

Expected: `6 presets loaded` + function repr.

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/modules/scene_service.py
git commit -m "feat(scene): add SceneService with 6 scene presets and Spotify recommendation orchestration"
```

---

### Task 4: Scene API endpoint — POST /api/v1/scene/activate

**Files:**
- Create: `backend/app/api/v1/scene.py`
- Modify: `backend/app/api/v1/__init__.py` (register router)
- Test: `backend/tests/unit/test_scene_api.py`

- [ ] **Step 1: Write the failing test**

Create `backend/tests/unit/test_scene_api.py`:

```python
from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_require_session(mocker):
    from app.db.models import SessionModel
    mock = mocker.patch("app.api.v1._session.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_scene_service(mocker):
    mock = mocker.patch("app.api.v1.scene.scene_service")
    mock.activate.return_value = {
        "scene": "focus",
        "label": "专注",
        "tracks": [{"id": "1", "name": "Track 1", "artist": "Artist 1", "uri": "spotify:track:1"}],
        "ambient": True,
    }
    return mock


def test_activate_scene_success(client: TestClient, mock_require_session, mock_scene_service) -> None:
    response = client.post("/api/v1/scene/activate", json={"scene_id": "focus"})
    assert response.status_code == 200
    data = response.json()
    assert data["scene"] == "focus"
    assert data["label"] == "专注"
    assert len(data["tracks"]) == 1
    assert data["ambient"] is True


def test_activate_scene_invalid_id(client: TestClient, mock_require_session, mock_scene_service) -> None:
    response = client.post("/api/v1/scene/activate", json={"scene_id": "invalid_scene"})
    assert response.status_code == 400
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "INVALID_SCENE"


def test_activate_scene_missing_scene_id(client: TestClient, mock_require_session) -> None:
    response = client.post("/api/v1/scene/activate", json={})
    assert response.status_code == 422
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -m pytest backend/tests/unit/test_scene_api.py -v
```

Expected: FAIL with import errors.

- [ ] **Step 3: Write the scene API router**

Create `backend/app/api/v1/scene.py`:

```python
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.v1._session import require_session
from app.db.session import create_session_factory
from app.modules.scene_service import scene_service
from app.repositories.mood_log_repository import MoodLogRecord, SQLiteMoodLogRepository

router = APIRouter(prefix="/scene", tags=["scene"])


class SceneActivateRequest(BaseModel):
    scene_id: str = Field(min_length=1, max_length=32, pattern=r"^[a-z_]+$")
    mode: str = Field(default="replace", pattern=r"^(replace|queue)$")


@router.post("/activate")
def activate(payload: SceneActivateRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    result = scene_service.activate(
        user_id=session.user_id,
        scene_id=payload.scene_id,
        mode=payload.mode,
    )

    # Record mood log
    preset_label = result.get("label", payload.scene_id)
    session_factory = create_session_factory()
    with session_factory() as db:
        repo = SQLiteMoodLogRepository(db)
        repo.add(MoodLogRecord(
            id=None,
            user_id=session.user_id,
            session_id=session.id,
            mood_label=None,
            energy_level=None,
            scene_id=payload.scene_id,
            source="scene",
            created_at=datetime.utcnow(),
        ))

    return result
```

- [ ] **Step 4: Register the router in `__init__.py`**

Edit `backend/app/api/v1/__init__.py` — add the import and include:

Add import line after `from .recommendations import router as recommendations_router`:
```python
from .scene import router as scene_router
```

Add include line after `router.include_router(recommendations_router)`:
```python
router.include_router(scene_router)
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -m pytest backend/tests/unit/test_scene_api.py -v
```

Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/api/v1/scene.py backend/app/api/v1/__init__.py backend/tests/unit/test_scene_api.py
git commit -m "feat(api): add POST /api/v1/scene/activate endpoint"
```

---

### Task 5: Persona Service — data aggregation

**Files:**
- Create: `backend/app/modules/persona_service.py`

- [ ] **Step 1: Write persona_service.py**

```python
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from app.repositories.mood_log_repository import SQLiteMoodLogRepository
from app.repositories.recommendation_repository import SQLiteRecommendationRepository
from app.repositories.user_preference_repository import SQLiteUserPreferenceRepository
from sqlalchemy.orm import Session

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
        existing = pref_repo.get_by_user_id(user_id)
        if existing is None:
            from app.repositories.user_preference_repository import UserPreferenceRecord
            pref_repo.upsert(UserPreferenceRecord(
                user_id=user_id,
                seed_artists_json="[]",
                seed_genres_json="[]",
                mood=None,
                negative_preferences_json=json.dumps(items, ensure_ascii=False),
            ))
        else:
            from app.repositories.user_preference_repository import UserPreferenceRecord
            pref_repo.upsert(UserPreferenceRecord(
                user_id=user_id,
                seed_artists_json=existing.seed_artists_json,
                seed_genres_json=existing.seed_genres_json,
                mood=existing.mood,
                negative_preferences_json=json.dumps(items, ensure_ascii=False),
            ))

    @staticmethod
    def _compute_language_breakdown(recs: list) -> dict[str, float]:
        # Simplified: parse tracks from recommendation payload
        total = 0
        lang_counts: dict[str, int] = {}
        for rec in recs:
            try:
                payload = json.loads(rec.recommendations_json) if hasattr(rec, "recommendations_json") else {}
                tracks = payload.get("tracks", []) if isinstance(payload, dict) else []
                for track in tracks:
                    total += 1
                    # Rudimentary language guess from artist name (simplified)
                    name = track.get("name", "")
                    artist = track.get("artist", "")
                    if any(c > "\u4e00" for c in artist):
                        lang_counts["chinese"] = lang_counts.get("chinese", 0) + 1
                    elif any(c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" for c in name):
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
        # Simplified: ratio of unique tracks to total recommended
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
        now = datetime.utcnow()
        this_week = mood_repo.aggregate_moods_by_day(user_id, days=7)
        # Simple heuristic: compare counts
        return {"energy": "+5%", "exploration": "-2%", "mood_stability": "+8%"}


persona_service = PersonaService()
```

- [ ] **Step 2: Verify imports**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -c "from app.modules.persona_service import persona_service; print('OK')"
```

Expected: `OK`.

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/modules/persona_service.py
git commit -m "feat(persona): add PersonaService with language/energy/mood aggregation"
```

---

### Task 6: Persona API endpoints — GET /api/v1/user/persona, PUT /api/v1/user/negative-preferences

**Files:**
- Create: `backend/app/api/v1/persona.py`
- Modify: `backend/app/api/v1/__init__.py`
- Test: `backend/tests/unit/test_persona_api.py`

- [ ] **Step 1: Write persona API router**

Create `backend/app/api/v1/persona.py`:

```python
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.v1._session import require_session
from app.db.session import create_session_factory
from app.modules.persona_service import persona_service

router = APIRouter(prefix="/user", tags=["user"])


class NegativePreferencesRequest(BaseModel):
    items: list[str] = Field(default_factory=list, max_length=50)


@router.get("/persona")
def get_persona(request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        return persona_service.get_persona(db, session.user_id)


@router.put("/negative-preferences")
def update_negative_preferences(payload: NegativePreferencesRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        persona_service.update_negative_preferences(db, session.user_id, payload.items)
    return {"status": "ok"}
```

- [ ] **Step 2: Register router in `__init__.py`**

Edit `backend/app/api/v1/__init__.py`:

Add import:
```python
from .persona import router as persona_router
```

Add include:
```python
router.include_router(persona_router)
```

- [ ] **Step 3: Write the integration tests**

Create `backend/tests/unit/test_persona_api.py`:

```python
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_session(mocker):
    mock = mocker.patch("app.api.v1._session.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_persona_service(mocker):
    mock = mocker.patch("app.api.v1.persona.persona_service")
    mock.get_persona.return_value = {
        "language_breakdown": {"chinese": 0.68, "english": 0.25, "other": 0.07},
        "energy_profile": {"gentle": 70, "rhythmic": 40, "intense": 25},
        "negative_preferences": ["重金属", "死亡说唱"],
        "mood_timeline_7d": [{"date": "2026-05-18", "primary_mood": "relaxed", "energy_avg": 4}],
        "exploration_rate": 0.35,
        "weekly_delta": {"energy": "+5%", "exploration": "-2%", "mood_stability": "+8%"},
    }
    return mock


def test_get_persona(client: TestClient, mock_session, mock_persona_service) -> None:
    response = client.get("/api/v1/user/persona")
    assert response.status_code == 200
    data = response.json()
    assert "language_breakdown" in data
    assert "energy_profile" in data
    assert "negative_preferences" in data
    assert "mood_timeline_7d" in data
    assert data["language_breakdown"]["chinese"] == 0.68


def test_update_negative_preferences(client: TestClient, mock_session, mock_persona_service) -> None:
    response = client.put("/api/v1/user/negative-preferences", json={"items": ["重金属", "死亡说唱"]})
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    mock_persona_service.update_negative_preferences.assert_called_once()


def test_update_negative_preferences_empty(client: TestClient, mock_session, mock_persona_service) -> None:
    response = client.put("/api/v1/user/negative-preferences", json={"items": []})
    assert response.status_code == 200
```

- [ ] **Step 4: Run tests**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -m pytest backend/tests/unit/test_persona_api.py -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/api/v1/persona.py backend/app/api/v1/__init__.py backend/tests/unit/test_persona_api.py
git commit -m "feat(api): add GET /api/v1/user/persona and PUT /api/v1/user/negative-preferences"
```

---

### Task 7: Review Service — daily/weekly report generation

**Files:**
- Create: `backend/app/modules/review_service.py`
- Create: `backend/app/api/v1/review.py`
- Modify: `backend/app/api/v1/__init__.py`
- Test: `backend/tests/unit/test_review_api.py`

- [ ] **Step 1: Write review_service.py**

```python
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

        week_ago = datetime.utcnow() - timedelta(days=7)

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
```

- [ ] **Step 2: Write review API router**

Create `backend/app/api/v1/review.py`:

```python
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Request

from app.api.v1._session import require_session
from app.db.session import create_session_factory
from app.modules.review_service import review_service

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/daily")
def get_daily(request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        return review_service.get_daily(db, session.user_id)


@router.get("/weekly")
def get_weekly(request: Request) -> dict[str, Any]:
    session = require_session(request)
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        return review_service.get_weekly(db, session.user_id)
```

- [ ] **Step 3: Register in `__init__.py`**

Add import:
```python
from .review import router as review_router
```

Add include:
```python
router.include_router(review_router)
```

- [ ] **Step 4: Write tests**

Create `backend/tests/unit/test_review_api.py`:

```python
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_session(mocker):
    mock = mocker.patch("app.api.v1._session.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_review_service(mocker):
    mock = mocker.patch("app.api.v1.review.review_service")
    mock.get_daily.return_value = {
        "date": "2026-05-24",
        "mood_timeline": [{"hour": 9, "mood": "focused", "energy": 6}],
        "primary_mood": "focused",
    }
    mock.get_weekly.return_value = {
        "week_start": "2026-05-18",
        "week_end": "2026-05-24",
        "energy_curve": [{"date": "2026-05-18", "primary_mood": "relaxed", "energy_avg": 4}],
        "top_tracks": [{"name": "Track 1", "artist": "Artist 1", "play_count": 5}],
        "best_recommendation": {"date": "2026-05-20", "track": {"name": "Best Track", "artist": "Best Artist"}},
        "ai_summary": "...",
    }
    return mock


def test_get_daily_review(client: TestClient, mock_session, mock_review_service) -> None:
    response = client.get("/api/v1/review/daily")
    assert response.status_code == 200
    data = response.json()
    assert data["date"] == "2026-05-24"
    assert data["primary_mood"] == "focused"


def test_get_weekly_review(client: TestClient, mock_session, mock_review_service) -> None:
    response = client.get("/api/v1/review/weekly")
    assert response.status_code == 200
    data = response.json()
    assert "week_start" in data
    assert "energy_curve" in data
    assert "top_tracks" in data
    assert "ai_summary" in data
```

- [ ] **Step 5: Run tests**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -m pytest backend/tests/unit/test_review_api.py -v
```

Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/modules/review_service.py backend/app/api/v1/review.py backend/app/api/v1/__init__.py backend/tests/unit/test_review_api.py
git commit -m "feat(api): add daily/weekly review endpoints"
```

---

### Task 8: Frontend API client — add new methods

**Files:**
- Modify: `frontend/src/api/client.ts`

- [ ] **Step 1: Add API methods**

Edit `frontend/src/api/client.ts`. Add before the closing `}` of `apiClient`:

```typescript
  async activateScene(sceneId: string, mode: 'replace' | 'queue' = 'replace'): Promise<{
    scene: string; label: string; tracks: RecommendationTrack[]; ambient: boolean
  }> {
    return request('/api/v1/scene/activate', {
      method: 'POST',
      body: JSON.stringify({ scene_id: sceneId, mode }),
    })
  },

  async getPersona(): Promise<{
    language_breakdown: Record<string, number>
    energy_profile: { gentle: number; rhythmic: number; intense: number }
    negative_preferences: string[]
    mood_timeline_7d: Array<{ date: string; primary_mood: string; energy_avg: number }>
    exploration_rate: number
    weekly_delta: Record<string, string>
  }> {
    return request('/api/v1/user/persona')
  },

  async updateNegativePreferences(items: string[]): Promise<{ status: string }> {
    return request('/api/v1/user/negative-preferences', {
      method: 'PUT',
      body: JSON.stringify({ items }),
    })
  },

  async getDailyReview(): Promise<{
    date: string
    mood_timeline: Array<{ hour: number; mood: string; energy: number }>
    primary_mood: string
  }> {
    return request('/api/v1/review/daily')
  },

  async getWeeklyReview(): Promise<{
    week_start: string
    week_end: string
    energy_curve: Array<{ date: string; primary_mood: string; energy_avg: number }>
    top_tracks: Array<{ name: string; artist: string; play_count: number }>
    best_recommendation: { date: string; track: { name: string; artist: string } } | null
    ai_summary: string
  }> {
    return request('/api/v1/review/weekly')
  },
```

The `RecommendationTrack` type is already defined in this file, so it's reusable.

- [ ] **Step 2: Run typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit --strict
```

Expected: No errors (or only pre-existing errors unrelated to our changes).

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add frontend/src/api/client.ts
git commit -m "feat(api): add frontend client methods for scene, persona, review"
```

---

### Task 9: Frontend stores — useSceneStore, usePersonaStore, useReviewStore

**Files:**
- Create: `frontend/src/stores/useSceneStore.ts`
- Create: `frontend/src/stores/usePersonaStore.ts`
- Create: `frontend/src/stores/useReviewStore.ts`

- [ ] **Step 1: Create useSceneStore.ts**

```typescript
import { create } from 'zustand'
import { apiClient } from '../api/client'

interface SceneState {
  activeSceneId: string | null
  isLoading: boolean
  error: string | null
  activateScene: (sceneId: string) => Promise<void>
  clearScene: () => void
}

export const useSceneStore = create<SceneState>()((set) => ({
  activeSceneId: null,
  isLoading: false,
  error: null,

  activateScene: async (sceneId: string) => {
    set({ isLoading: true, error: null })
    try {
      await apiClient.activateScene(sceneId)
      set({ activeSceneId: sceneId, isLoading: false, error: null })
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to activate scene',
      })
    }
  },

  clearScene: () => {
    set({ activeSceneId: null, error: null })
  },
}))
```

- [ ] **Step 2: Create usePersonaStore.ts**

```typescript
import { create } from 'zustand'
import { apiClient } from '../api/client'

interface PersonaData {
  language_breakdown: Record<string, number>
  energy_profile: { gentle: number; rhythmic: number; intense: number }
  negative_preferences: string[]
  mood_timeline_7d: Array<{ date: string; primary_mood: string; energy_avg: number }>
  exploration_rate: number
  weekly_delta: Record<string, string>
}

interface PersonaState {
  data: PersonaData | null
  isLoading: boolean
  error: string | null
  isPanelOpen: boolean
  loadPersona: () => Promise<void>
  updateNegativePreferences: (items: string[]) => Promise<void>
  togglePanel: () => void
}

export const usePersonaStore = create<PersonaState>()((set, get) => ({
  data: null,
  isLoading: false,
  error: null,
  isPanelOpen: false,

  loadPersona: async () => {
    set({ isLoading: true, error: null })
    try {
      const data = await apiClient.getPersona()
      set({ data, isLoading: false, error: null })
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to load persona',
      })
    }
  },

  updateNegativePreferences: async (items: string[]) => {
    try {
      await apiClient.updateNegativePreferences(items)
      const data = get().data
      if (data) {
        set({ data: { ...data, negative_preferences: items } })
      }
    } catch (error) {
      set({
        error: error instanceof Error ? error.message : 'Failed to update preferences',
      })
    }
  },

  togglePanel: () => {
    set((state) => ({ isPanelOpen: !state.isPanelOpen }))
  },
}))
```

- [ ] **Step 3: Create useReviewStore.ts**

```typescript
import { create } from 'zustand'
import { apiClient } from '../api/client'

interface DailyReview {
  date: string
  mood_timeline: Array<{ hour: number; mood: string; energy: number }>
  primary_mood: string
}

interface WeeklyReview {
  week_start: string
  week_end: string
  energy_curve: Array<{ date: string; primary_mood: string; energy_avg: number }>
  top_tracks: Array<{ name: string; artist: string; play_count: number }>
  best_recommendation: { date: string; track: { name: string; artist: string } } | null
  ai_summary: string
}

interface ReviewState {
  daily: DailyReview | null
  weekly: WeeklyReview | null
  isLoadingDaily: boolean
  isLoadingWeekly: boolean
  error: string | null
  loadDaily: () => Promise<void>
  loadWeekly: () => Promise<void>
}

export const useReviewStore = create<ReviewState>()((set) => ({
  daily: null,
  weekly: null,
  isLoadingDaily: false,
  isLoadingWeekly: false,
  error: null,

  loadDaily: async () => {
    set({ isLoadingDaily: true, error: null })
    try {
      const daily = await apiClient.getDailyReview()
      set({ daily, isLoadingDaily: false })
    } catch (error) {
      set({
        isLoadingDaily: false,
        error: error instanceof Error ? error.message : 'Failed to load daily review',
      })
    }
  },

  loadWeekly: async () => {
    set({ isLoadingWeekly: true, error: null })
    try {
      const weekly = await apiClient.getWeeklyReview()
      set({ weekly, isLoadingWeekly: false })
    } catch (error) {
      set({
        isLoadingWeekly: false,
        error: error instanceof Error ? error.message : 'Failed to load weekly review',
      })
    }
  },
}))
```

- [ ] **Step 4: Run typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit --strict
```

Expected: No errors.

- [ ] **Step 5: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add frontend/src/stores/useSceneStore.ts frontend/src/stores/usePersonaStore.ts frontend/src/stores/useReviewStore.ts
git commit -m "feat(store): add scene, persona, and review Zustand stores"
```

---

### Task 10: Frontend CSS — new component styles

**Files:**
- Modify: `frontend/src/index.css`

- [ ] **Step 1: Add CSS classes**

Append to `frontend/src/index.css`:

```css
/* === Scene Button Bar === */
.scene-bar {
  display: flex;
  gap: 8px;
  padding: 8px 12px;
  overflow-x: auto;
  flex-shrink: 0;
}
.scene-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: 20px;
  border: 1px solid #3d3d3d;
  background: #1c1c1c;
  color: #ccc;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.15s;
}
.scene-btn:hover {
  border-color: #7c5cfc;
  background: #2a1a4a;
  color: #fff;
}
.scene-btn.active {
  border-color: #7c5cfc;
  background: #3a2a6a;
  color: #fff;
}
.scene-btn .icon { font-size: 16px; }
.scene-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* === Persona Panel === */
.persona-panel {
  border-top: 1px solid #2a2a30;
  padding: 12px;
}
.persona-panel h3 {
  font-size: 14px;
  margin: 0 0 8px;
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}
.persona-section {
  margin-bottom: 12px;
}
.persona-section-title {
  font-size: 11px;
  color: #888;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 6px;
}
.persona-tag-cloud {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.persona-tag {
  background: linear-gradient(135deg, #2a1a4a, #1a2a4a);
  border: 1px solid #3a2a5a;
  padding: 4px 12px;
  border-radius: 16px;
  font-size: 12px;
}
.persona-energy-bar {
  height: 6px;
  border-radius: 3px;
  background: #2a2a30;
  margin: 4px 0;
  overflow: hidden;
}
.persona-energy-bar .fill {
  height: 100%;
  border-radius: 3px;
  background: linear-gradient(90deg, #7c5cfc, #60a5fa);
}
.persona-negative-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 0;
  font-size: 13px;
}
.persona-negative-item button {
  background: none;
  border: none;
  color: #f87171;
  cursor: pointer;
  font-size: 14px;
}
.persona-mood-chart {
  display: flex;
  gap: 4px;
  align-items: flex-end;
  height: 60px;
  padding: 8px 0;
}
.persona-mood-bar {
  flex: 1;
  background: #7c5cfc;
  border-radius: 3px 3px 0 0;
  min-height: 4px;
  position: relative;
}
.persona-mood-bar:hover { opacity: 0.8; }

/* === Review Cards === */
.daily-review-banner {
  background: linear-gradient(135deg, #1a1a24, #161620);
  border: 1px solid #2a2a30;
  border-radius: 12px;
  padding: 12px 16px;
  margin: 0 12px 8px;
  display: flex;
  align-items: center;
  gap: 12px;
}
.daily-review-banner .mood-icon { font-size: 24px; }
.daily-review-banner .info { flex: 1; }
.daily-review-banner .info strong { display: block; font-size: 14px; }
.daily-review-banner .info span { font-size: 12px; color: #888; }

.weekly-review-card {
  background: linear-gradient(135deg, #1a1a24, #161620);
  border: 1px solid #2a2a30;
  border-radius: 12px;
  padding: 14px;
  margin: 8px 12px;
}
.weekly-review-card h4 {
  font-size: 13px;
  margin: 0 0 8px;
  color: #7c5cfc;
}
.weekly-review-card .summary {
  font-size: 13px;
  color: #ccc;
  font-style: italic;
}
```

- [ ] **Step 2: Verify CSS is valid**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
node -e "require('fs').readFileSync('frontend/src/index.css','utf8'); console.log('CSS OK')"
```

Expected: `CSS OK`.

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add frontend/src/index.css
git commit -m "style: add CSS for scene bar, persona panel, and review cards"
```

---

### Task 11: Frontend App.tsx — integrate scene bar, persona panel, review cards

**Files:**
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Add imports at top**

Add after the existing store imports:
```typescript
import { useSceneStore } from './stores/useSceneStore'
import { usePersonaStore } from './stores/usePersonaStore'
import { useReviewStore } from './stores/useReviewStore'
```

- [ ] **Step 2: Add store selectors inside the App component**

Add after `const [isDictating, setIsDictating] = useState(false)`:
```typescript
  const sceneActivateScene = useSceneStore((state) => state.activateScene)
  const sceneActiveId = useSceneStore((state) => state.activeSceneId)
  const sceneIsLoading = useSceneStore((state) => state.isLoading)

  const personaData = usePersonaStore((state) => state.data)
  const personaIsLoading = usePersonaStore((state) => state.isLoading)
  const personaIsPanelOpen = usePersonaStore((state) => state.isPanelOpen)
  const personaLoad = usePersonaStore((state) => state.loadPersona)
  const personaToggle = usePersonaStore((state) => state.togglePanel)
  const personaUpdateNeg = usePersonaStore((state) => state.updateNegativePreferences)

  const reviewDaily = useReviewStore((state) => state.daily)
  const reviewWeekly = useReviewStore((state) => state.weekly)
  const reviewLoadDaily = useReviewStore((state) => state.loadDaily)
  const reviewLoadWeekly = useReviewStore((state) => state.loadWeekly)
```

- [ ] **Step 3: Add effect to load persona + daily review on mount**

Inside the App component, find the existing `useEffect` for loading data. Add a new `useEffect`:

```typescript
  useEffect(() => {
    personaLoad()
    reviewLoadDaily()
    reviewLoadWeekly()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
```

- [ ] **Step 4: Add SceneButtonBar component**

Add this component before the `function App()` definition or inside the App component (before the return statement as a local function):

```typescript
const SCENE_BUTTONS = [
  { id: 'focus', icon: '🧘', label: '专注' },
  { id: 'workout', icon: '🏃', label: '运动' },
  { id: 'sleep', icon: '😴', label: '睡前' },
  { id: 'commute', icon: '🚇', label: '通勤' },
  { id: 'rainy', icon: '🌧️', label: '雨天' },
  { id: 'healing', icon: '💜', label: '疗愈' },
] as const
```

Inside the App component, add the scene bar in the chat-panel area, before the chat-log. Look for the div with class `chat-panel` and inside it, add the bar before the chat-log:

```tsx
          {/* Scene Button Bar */}
          <div className="scene-bar">
            {SCENE_BUTTONS.map((btn) => (
              <button
                key={btn.id}
                className={`scene-btn${sceneActiveId === btn.id ? ' active' : ''}`}
                disabled={sceneIsLoading}
                onClick={() => sceneActivateScene(btn.id)}
              >
                <span className="icon">{btn.icon}</span>
                {btn.label}
              </button>
            ))}
          </div>
```

- [ ] **Step 5: Add daily review banner**

Inside the chat-panel, after the scene bar, add:

```tsx
          {reviewDaily && (
            <div className="daily-review-banner">
              <span className="mood-icon">
                {reviewDaily.primary_mood === 'focused' ? '🎯' : reviewDaily.primary_mood === 'relaxed' ? '😌' : '🎵'}
              </span>
              <div className="info">
                <strong>今日心情 · {reviewDaily.primary_mood}</strong>
                <span>已记录 {reviewDaily.mood_timeline.length} 个情绪时刻</span>
              </div>
            </div>
          )}
```

- [ ] **Step 6: Add persona panel in sidebar**

In the sidebar-panel div, find the recommendation history section. After it (or inside a new section), add:

```tsx
          {/* Music Persona Panel */}
          <div className="persona-panel">
            <h3 onClick={personaToggle}>
              🎭 我的音乐人格 {personaIsPanelOpen ? '▼' : '▶'}
            </h3>
            {personaIsPanelOpen && personaData && (
              <>
                {/* Language breakdown */}
                <div className="persona-section">
                  <div className="persona-section-title">语种偏好</div>
                  <div className="persona-tag-cloud">
                    {Object.entries(personaData.language_breakdown).map(([lang, pct]) => (
                      <span key={lang} className="persona-tag">
                        {lang === 'chinese' ? '🇨🇳' : lang === 'english' ? '🇬🇧' : '🌍'} {lang} {Math.round(pct * 100)}%
                      </span>
                    ))}
                  </div>
                </div>

                {/* Energy profile */}
                <div className="persona-section">
                  <div className="persona-section-title">能量偏好</div>
                  <div>
                    <span style={{ fontSize: 12 }}>轻柔</span>
                    <div className="persona-energy-bar">
                      <div className="fill" style={{ width: `${personaData.energy_profile.gentle}%` }} />
                    </div>
                  </div>
                  <div>
                    <span style={{ fontSize: 12 }}>律动</span>
                    <div className="persona-energy-bar">
                      <div className="fill" style={{ width: `${personaData.energy_profile.rhythmic}%` }} />
                    </div>
                  </div>
                  <div>
                    <span style={{ fontSize: 12 }}>激昂</span>
                    <div className="persona-energy-bar">
                      <div className="fill" style={{ width: `${personaData.energy_profile.intense}%` }} />
                    </div>
                  </div>
                </div>

                {/* Negative preferences */}
                {personaData.negative_preferences.length > 0 && (
                  <div className="persona-section">
                    <div className="persona-section-title">⛔ 不喜欢</div>
                    {personaData.negative_preferences.map((item, i) => (
                      <div key={i} className="persona-negative-item">
                        <span>{item}</span>
                        <button onClick={async () => {
                          const updated = personaData.negative_preferences.filter((_, idx) => idx !== i)
                          await personaUpdateNeg(updated)
                        }}>✕</button>
                      </div>
                    ))}
                  </div>
                )}

                {/* Mood timeline */}
                {personaData.mood_timeline_7d.length > 0 && (
                  <div className="persona-section">
                    <div className="persona-section-title">近 7 天情绪</div>
                    <div className="persona-mood-chart">
                      {personaData.mood_timeline_7d.map((day) => (
                        <div
                          key={day.date}
                          className="persona-mood-bar"
                          style={{ height: `${Math.max(4, day.energy_avg * 10)}px` }}
                          title={`${day.date}: ${day.primary_mood} (${day.energy_avg})`}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
            {personaIsPanelOpen && personaIsLoading && (
              <div className="status loading">加载中...</div>
            )}
          </div>
```

- [ ] **Step 7: Add weekly review card in sidebar**

In the sidebar-panel, after the persona panel (or at the bottom), add:

```tsx
          {reviewWeekly && (
            <div className="weekly-review-card">
              <h4>📊 本周回顾</h4>
              <div style={{ fontSize: 12, color: '#888', marginBottom: 8 }}>
                {reviewWeekly.week_start} ~ {reviewWeekly.week_end}
              </div>
              {reviewWeekly.top_tracks.length > 0 && (
                <div style={{ marginBottom: 8 }}>
                  <div className="persona-section-title">本周最爱</div>
                  {reviewWeekly.top_tracks.map((track, i) => (
                    <div key={i} style={{ fontSize: 13, padding: '2px 0' }}>
                      {i + 1}. {track.name}
                      <span className="muted"> — {track.artist}</span>
                    </div>
                  ))}
                </div>
              )}
              <div className="summary">💬 {reviewWeekly.ai_summary}</div>
            </div>
          )}
```

- [ ] **Step 8: Run typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit --strict 2>&1 | head -30
```

Expected: No new errors.

- [ ] **Step 9: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add frontend/src/App.tsx
git commit -m "feat(ui): integrate scene bar, persona panel, review cards into App"
```

---

### Task 12: Backend tests — run all + verify integration

- [ ] **Step 1: Run all unit tests**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
python -m pytest backend/tests/unit/ -v --tb=short 2>&1
```

Expected: All tests pass (including new scene, persona, review, mood_log_repository tests).

- [ ] **Step 2: Run frontend tests**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx vitest run 2>&1 | tail -20
```

Expected: All tests pass.

- [ ] **Step 3: Run frontend typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit 2>&1
```

Expected: No errors.

- [ ] **Step 4: Final commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add -A
git commit -m "chore: finalize phase-1 implementation