# AgentMusic Round 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix DB session overhead, complete scene play loop, add persona editing UI, and build playlist generation.

**Architecture:** 4 independent items done sequentially. Item 1 refactors DB access across all routers; Items 2-3 are frontend-only; Item 4 adds a new backend module + API + Spotify integration.

**Tech Stack:** FastAPI + SQLAlchemy + SQLite (backend), React 19 + Zustand + TypeScript + Vite (frontend), Spotify Web API

---

## File Map

### Item 1: Tech Debt

| Action | File |
|--------|------|
| Create | `backend/app/db/dependencies.py` |
| Modify | `backend/app/db/session.py` |
| Modify | `backend/app/main.py` |
| Modify | `backend/app/api/v1/scene.py` |
| Modify | `backend/app/api/v1/persona.py` |
| Modify | `backend/app/api/v1/review.py` |
| Modify | `backend/app/api/v1/agent.py` |
| Modify | `backend/app/api/v1/auth.py` |
| Modify | `backend/app/api/v1/recommendations.py` |
| Modify | `backend/app/api/v1/debug.py` |

### Item 2: Scene Button Play Loop

| Action | File |
|--------|------|
| Modify | `frontend/src/stores/useSceneStore.ts` |

### Item 3: Persona Editable

| Action | File |
|--------|------|
| Modify | `frontend/src/App.tsx` |
| Modify | `frontend/src/index.css` |

### Item 4: Playlist Generation

| Action | File |
|--------|------|
| Create | `backend/app/modules/playlist_service.py` |
| Create | `backend/app/api/v1/playlist_generator.py` |
| Modify | `backend/app/api/v1/__init__.py` |
| Modify | `backend/app/modules/spotify_client.py` |
| Create | `backend/tests/unit/test_playlist_generator_api.py` |
| Modify | `frontend/src/api/client.ts` |

---

### Task 1: SQLite connect args + create dependences.py

**Files:**
- Modify: `backend/app/db/session.py`
- Create: `backend/app/db/dependencies.py`
- Modify: `backend/app/main.py`

- [ ] **Step 1: Add SQLite concurrency params to `session.py`**

Edit `backend/app/db/session.py` — add `connect_args` to `create_engine`:

```python
def create_sqlite_engine(database_url: str = "sqlite:///./agentmusic.db") -> Engine:
    return create_engine(
        database_url,
        future=True,
        connect_args={"check_same_thread": False, "timeout": 30},
    )
```

- [ ] **Step 2: Create `backend/app/db/dependencies.py`**

```python
from __future__ import annotations

from typing import Generator

from sqlalchemy.orm import Session

from app.db.session import create_session_factory

# Global session factory, set once at startup.
_session_factory = None  # type: ignore


def init_session_factory(database_url: str) -> None:
    global _session_factory
    _session_factory = create_session_factory(database_url)


def get_db() -> Generator[Session, None, None]:
    if _session_factory is None:
        raise RuntimeError("Session factory not initialized")
    with _session_factory() as session:
        yield session
```

- [ ] **Step 3: Update `main.py` to call `init_session_factory`**

Edit `backend/app/main.py`. Add import after `from app.db.session import create_sqlite_engine`:

```python
from app.db.dependencies import init_session_factory
```

Add this after `settings = get_settings()` and before `engine = create_sqlite_engine(...)`:

```python
init_session_factory(settings.database_url)
```

Result:

```python
settings = get_settings()
logger.info("Config loaded (DATABASE_URL + SPOTIFY_*/GLM_*/SESSION_* envs)")
init_session_factory(settings.database_url)
engine = create_sqlite_engine(settings.database_url)
```

- [ ] **Step 4: Verify basic import**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/backend
.venv/bin/python -c "from app.db.dependencies import init_session_factory, get_db; print('OK')"
```

Expected: OK

- [ ] **Step 5: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/db/session.py backend/app/db/dependencies.py backend/app/main.py
git commit -m "refactor(db): add SQLite concurrency params and global session factory"
```

---

### Task 2–8: Replace `create_session_factory` with `Depends(get_db)` in 7 routers

Each of the 7 router files follows the same pattern. The core change is:

**Before:**
```python
session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
with session_factory() as db:
    repo = XXXRepository(db)
```

**After:**
```python
from fastapi import Depends
from app.db.dependencies import get_db
from sqlalchemy.orm import Session

# In the function signature, add:
# db: Session = Depends(get_db)
# Then:
repo = XXXRepository(db)
```

Since all 7 files are independent, they can be done as one batch:

- [ ] **Step 1: Batch edit all 7 routers**

For each router, read the file and apply the same refactoring pattern. The 7 files and their functions that need the `db` parameter:

| File | Functions | Current `create_session_factory()` calls |
|------|-----------|----------------------------------------|
| `api/v1/scene.py` | `activate()` | 1 |
| `api/v1/persona.py` | `get_persona()`, `update_negative_preferences()` | 2 |
| `api/v1/review.py` | `get_daily()`, `get_weekly()` | 2 |
| `api/v1/agent.py` | `command()` | 1 |
| `api/v1/auth.py` | `callback()` | 1 |
| `api/v1/recommendations.py` | `generate()`, `list_history()`, `create_history()`, `get_history_detail()` | 4 |
| `api/v1/debug.py` | `get_spotify_scopes()` | 1 |

**Example — `scene.py`:**

Before:
```python
from app.db.session import create_session_factory
# ...
def activate(payload: SceneActivateRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    result = scene_service.activate(user_id=session.user_id, scene_id=payload.scene_id, mode=payload.mode)
    session_factory = create_session_factory()
    with session_factory() as db:
        repo = SQLiteMoodLogRepository(db)
        repo.add(MoodLogRecord(id=None, user_id=session.user_id, session_id=session.id, ...))
    return result
```

After:
```python
from fastapi import Depends
from sqlalchemy.orm import Session
from app.db.dependencies import get_db
# remove: from app.db.session import create_session_factory
# ...
def activate(payload: SceneActivateRequest, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = require_session(request)
    result = scene_service.activate(user_id=session.user_id, scene_id=payload.scene_id, mode=payload.mode)
    repo = SQLiteMoodLogRepository(db)
    repo.add(MoodLogRecord(id=None, user_id=session.user_id, session_id=session.id, ...))
    return result
```

**Example — `auth.py`:**

Before:
```python
def callback(state: str, code: str | None = None, scope: str | None = None) -> RedirectResponse:
    session_factory = create_session_factory(os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db"))
    with session_factory() as db:
        result = auth_service.handle_callback(state=state, code=code, scope=scope, db=db)
```

After:
```python
def callback(state: str, code: str | None = None, scope: str | None = None, db: Session = Depends(get_db)) -> RedirectResponse:
    result = auth_service.handle_callback(state=state, code=code, scope=scope, db=db)
```

**Example — `recommendations.py` (4 functions):**

For each function that previously created its own session factory, add `db: Session = Depends(get_db)` and remove the `with` block.

- [ ] **Step 2: Verify all tests still pass**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
.venv/bin/python -m pytest backend/tests/unit/ -v --tb=short 2>&1 | tail -20
```

Expected: All tests pass (the tests mock `require_session` but `get_db` might need mocking too if a test exercises it). Note: existing tests mock at the `require_session` level and create their own DB sessions, so this change should be transparent to tests unless a test directly hits a function that now calls `Depends(get_db)`. The FastAPI `TestClient` will automatically resolve `Depends` — but `get_db` will call the global `_session_factory`. If tests hit endpoints that use `get_db`, they may fail if `_session_factory` is None.

Run the tests. If they fail for a specific endpoint, add a fixture that calls `init_session_factory('sqlite:///:memory:')` in `conftest.py`:

```python
# Add to backend/tests/conftest.py at the top
from app.db.dependencies import init_session_factory

@pytest.fixture(scope="session", autouse=True)
def init_test_db():
    init_session_factory("sqlite:///:memory:")
    yield
```

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/api/v1/scene.py backend/app/api/v1/persona.py backend/app/api/v1/review.py backend/app/api/v1/agent.py backend/app/api/v1/auth.py backend/app/api/v1/recommendations.py backend/app/api/v1/debug.py
git commit -m "refactor(api): replace create_session_factory with Depends(get_db)"
```

---

### Task 9: Scene button — auto-play after activation

**Files:**
- Modify: `frontend/src/stores/useSceneStore.ts`

- [ ] **Step 1: Update `useSceneStore.ts` to auto-play**

Edit `/Users/brilliant751/Desktop/TongJi/AgentMusic/frontend/src/stores/useSceneStore.ts`:

```typescript
import { create } from 'zustand'
import { apiClient } from '../api/client'

interface SceneState {
  activeSceneId: string | null
  isLoading: boolean
  error: string | null
  activateScene: (sceneId: string, mode?: 'replace' | 'queue') => Promise<void>
  clearScene: () => void
}

export const useSceneStore = create<SceneState>()((set) => ({
  activeSceneId: null,
  isLoading: false,
  error: null,

  activateScene: async (sceneId: string, mode: 'replace' | 'queue' = 'replace') => {
    set({ isLoading: true, error: null })
    try {
      const result = await apiClient.activateScene(sceneId, mode)
      if (mode === 'replace' && result.tracks.length > 0) {
        await apiClient.sendPlaybackControl('play', {
          uris: result.tracks.map((t) => t.uri ?? `spotify:track:${t.id}`),
        })
      }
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

- [ ] **Step 2: Run frontend typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit
```

Expected: No errors.

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add frontend/src/stores/useSceneStore.ts
git commit -m "feat(scene): auto-play first track after scene activation"
```

---

### Task 10: Persona negative preferences — add input UI

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/index.css`

- [ ] **Step 1: Add state and handlers to App.tsx**

In `App.tsx`, find the area where persona panel is rendered. Add a new `useState` near the other useState declarations (around line 102):

```typescript
const [newNegativePref, setNewNegativePref] = useState('')
```

In the persona panel's negative preferences section, replace the existing block with this enhanced version:

```tsx
{/* Negative preferences */}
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
  <div className="persona-add-negative" style={{ display: 'flex', gap: 6, marginTop: 6 }}>
    <input
      type="text"
      placeholder="输入不喜欢的类型..."
      value={newNegativePref}
      onChange={(e) => setNewNegativePref(e.target.value)}
      style={{ flex: 1, fontSize: 12, padding: '4px 8px', borderRadius: 6, border: '1px solid #3a3a3a', background: '#1a1a1a', color: '#eaeaea' }}
    />
    <button
      style={{ padding: '4px 10px', fontSize: 12, background: '#7c5cfc', border: 'none', borderRadius: 6, color: '#fff', cursor: 'pointer' }}
      disabled={!newNegativePref.trim()}
      onClick={async () => {
        const updated = [...(personaData?.negative_preferences ?? []), newNegativePref.trim()]
        await personaUpdateNeg(updated)
        setNewNegativePref('')
      }}
    >
      添加
    </button>
  </div>
</div>
```

- [ ] **Step 2: Add CSS class**

Append to `frontend/src/index.css` (after the existing persona-negative-item rules):

```css
.persona-add-negative input::placeholder {
  color: #666;
}
.persona-add-negative button:hover {
  opacity: 0.85;
}
```

- [ ] **Step 3: Run typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit
```

Expected: No errors.

- [ ] **Step 4: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add frontend/src/App.tsx frontend/src/index.css
git commit -m "feat(persona): add editable negative preferences with add/remove UI"
```

---

### Task 11: Register router for persona update — fix backend

The `PUT /api/v1/user/negative-preferences` route already exists in `persona.py`. Verify it is registered in `api/v1/__init__.py`:

- [ ] **Step 1: Confirm `persona_router` is registered**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
grep -n "persona" backend/app/api/v1/__init__.py
```

Expected output confirming import + include_router.

---

### Task 12: Add `create_playlist` and `add_tracks_to_playlist` to SpotifyClient

**Files:**
- Modify: `backend/app/modules/spotify_client.py`

- [ ] **Step 1: Add methods to `SpotifyClient`**

Edit `backend/app/modules/spotify_client.py`. Add two methods after `search_track` (before `_post_token`):

```python
    def create_playlist(self, access_token: str, name: str, description: str = "", public: bool = False) -> dict[str, Any]:
        user = self.get_current_user_profile(access_token)
        user_id = user.get("id")
        if not isinstance(user_id, str):
            raise AppError(code="SPOTIFY_USER_ID_MISSING", message="Could not determine Spotify user ID", status_code=502)
        return self._request_api(
            "POST",
            f"/users/{user_id}/playlists",
            access_token=access_token,
            json_body={
                "name": name,
                "description": description,
                "public": public,
            },
        )

    def add_tracks_to_playlist(self, access_token: str, playlist_id: str, uris: list[str]) -> dict[str, Any]:
        sanitized = [str(u) for u in uris if isinstance(u, str) and u.strip() and u.startswith("spotify:track:")]
        if not sanitized:
            raise AppError(code="NO_VALID_TRACK_URIS", message="No valid Spotify track URIs provided", status_code=400)
        # Spotify API accepts up to 100 tracks per request
        chunks = [sanitized[i:i + 100] for i in range(0, len(sanitized), 100)]
        results = []
        for chunk in chunks:
            result = self._request_api(
                "POST",
                f"/playlists/{playlist_id}/tracks",
                access_token=access_token,
                json_body={"uris": chunk},
            )
            results.append(result)
        return {"snapshot_ids": results}
```

- [ ] **Step 2: Verify import**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/backend
.venv/bin/python -c "from app.modules.spotify_client import spotify_client; print(hasattr(spotify_client, 'create_playlist'), hasattr(spotify_client, 'add_tracks_to_playlist'))"
```

Expected: `True True`

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/modules/spotify_client.py
git commit -m "feat(spotify): add create_playlist and add_tracks_to_playlist methods"
```

---

### Task 13: Create PlaylistService module

**Files:**
- Create: `backend/app/modules/playlist_service.py`

- [ ] **Step 1: Create `playlist_service.py`**

```python
from __future__ import annotations

import json
import logging
from typing import Any

from app.core.errors import AppError
from app.modules.spotify_client import get_valid_access_token, spotify_client

logger = logging.getLogger(__name__)


# LLM prompt for generating playlist name and description
_PLAYLIST_NAME_PROMPT = """你是一个音乐播放列表命名专家。根据用户描述的主题，生成：
1. 一个中文列表名（4-10字，有品味）
2. 一句中文描述（10-20字）

用户主题：{prompt}

只返回JSON：
{{"name": "...", "description": "..."}}
"""


class PlaylistService:
    def generate(self, user_id: str, prompt: str, count: int = 12) -> dict[str, Any]:
        access_token = get_valid_access_token(user_id)

        # 1. Search tracks based on prompt
        search = spotify_client.search_track(access_token, prompt, limit=count)
        items = (((search.get("tracks") or {}).get("items")) or [])
        if not items:
            raise AppError(
                code="TRACK_SEARCH_EMPTY",
                message=f"No tracks found for prompt: {prompt}",
                status_code=404,
            )

        tracks = self._map_tracks(items)
        track_uris = [t["uri"] for t in tracks if t.get("uri")]

        # 2. Generate name + description via LLM
        name, description = self._generate_name_and_description(prompt)

        # 3. Create Spotify playlist
        playlist = spotify_client.create_playlist(access_token, name, description, public=False)

        # 4. Add tracks
        spotify_client.add_tracks_to_playlist(access_token, playlist["id"], track_uris)

        return {
            "playlist_id": playlist["id"],
            "name": name,
            "description": description,
            "uri": playlist.get("uri", ""),
            "external_url": playlist.get("external_urls", {}).get("spotify", ""),
            "tracks_count": len(tracks),
        }

    @staticmethod
    def _generate_name_and_description(prompt: str) -> tuple[str, str]:
        try:
            from zai import ZaiClient
            import os
            api_key = os.getenv("ZAI_API_KEY")
            if not api_key:
                raise ValueError("ZAI_API_KEY not configured")
            model = os.getenv("ZAI_MODEL", "glm-4.7-flash")
            client = ZaiClient(api_key=api_key, max_retries=0)
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "你是一个音乐播放列表命名专家。只返回JSON，不要多余文字。"},
                    {"role": "user", "content": _PLAYLIST_NAME_PROMPT.format(prompt=prompt)},
                ],
                temperature=0.3,
                max_tokens=256,
            )
            content = (response.choices[0].message.content or "").strip()
            # Extract JSON from possible markdown fences
            import re
            fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", content, re.DOTALL | re.IGNORECASE)
            if fenced:
                content = fenced.group(1).strip()
            payload = json.loads(content)
            name = payload.get("name", f"{prompt} 精选")
            description = payload.get("description", f"AI 根据「{prompt}」生成的播放列表")
            return name, description
        except Exception as exc:
            logger.warning("LLM name generation failed, using fallback: %s", exc)
            return f"{prompt} 精选", f"AI 根据「{prompt}」生成的播放列表"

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


playlist_service = PlaylistService()
```

- [ ] **Step 2: Verify import**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/backend
.venv/bin/python -c "from app.modules.playlist_service import playlist_service; print('OK')"
```

Expected: OK (may show GLM import warning — that's fine).

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/modules/playlist_service.py
git commit -m "feat(playlist): add PlaylistService with track search, LLM naming, Spotify creation"
```

---

### Task 14: Playlist generation API endpoint

**Files:**
- Create: `backend/app/api/v1/playlist_generator.py`
- Modify: `backend/app/api/v1/__init__.py`
- Create: `backend/tests/unit/test_playlist_generator_api.py`
- Modify: `frontend/src/api/client.ts`

- [ ] **Step 1: Create `playlist_generator.py`**

```python
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1._session import require_session
from app.db.dependencies import get_db
from app.modules.playlist_service import playlist_service

router = APIRouter(prefix="/playlist", tags=["playlist"])


class PlaylistGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=500)
    count: int = Field(default=12, ge=1, le=50)


@router.post("/generate")
def generate(payload: PlaylistGenerateRequest, request: Request) -> dict[str, Any]:
    session = require_session(request)
    return playlist_service.generate(
        user_id=session.user_id,
        prompt=payload.prompt,
        count=payload.count,
    )
```

- [ ] **Step 2: Register in `__init__.py`**

Edit `backend/app/api/v1/__init__.py`:

Add import after `from .playlists import router as playlists_router`:
```python
from .playlist_generator import router as playlist_generator_router
```

Add include after `router.include_router(playlists_router)`:
```python
router.include_router(playlist_generator_router)
```

- [ ] **Step 3: Write test**

Create `backend/tests/unit/test_playlist_generator_api.py`:

```python
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_require_session(mocker):
    mock = mocker.patch("app.api.v1.playlist_generator.require_session")
    mock.return_value = type("SessionRecord", (), {"id": "sess1", "user_id": "user1"})()
    return mock


@pytest.fixture
def mock_playlist_service(mocker):
    mock = mocker.patch("app.api.v1.playlist_generator.playlist_service")
    mock.generate.return_value = {
        "playlist_id": "p123",
        "name": "测试歌单",
        "description": "AI 生成的测试歌单",
        "uri": "spotify:playlist:p123",
        "external_url": "https://open.spotify.com/playlist/p123",
        "tracks_count": 12,
    }
    return mock


def test_generate_playlist_success(client: TestClient, mock_require_session, mock_playlist_service) -> None:
    response = client.post("/api/v1/playlist/generate", json={"prompt": "周末爵士", "count": 10})
    assert response.status_code == 200
    data = response.json()
    assert data["playlist_id"] == "p123"
    assert data["name"] == "测试歌单"
    assert data["tracks_count"] == 12


def test_generate_playlist_missing_prompt(client: TestClient, mock_require_session) -> None:
    response = client.post("/api/v1/playlist/generate", json={})
    assert response.status_code == 422


def test_generate_playlist_too_many(client: TestClient, mock_require_session) -> None:
    response = client.post("/api/v1/playlist/generate", json={"prompt": "test", "count": 100})
    assert response.status_code == 422
```

- [ ] **Step 4: Run tests**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
.venv/bin/python -m pytest backend/tests/unit/test_playlist_generator_api.py -v
```

Expected: 3 passed.

- [ ] **Step 5: Add frontend API client method**

Edit `frontend/src/api/client.ts`. Add before the closing `}` of `apiClient`:

```typescript
  async generatePlaylist(prompt: string, count = 12): Promise<{
    playlist_id: string
    name: string
    description: string
    uri: string
    external_url: string
    tracks_count: number
  }> {
    return request('/api/v1/playlist/generate', {
      method: 'POST',
      body: JSON.stringify({ prompt, count }),
    })
  },
```

- [ ] **Step 6: Frontend typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit
```

Expected: No errors.

- [ ] **Step 7: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add backend/app/api/v1/playlist_generator.py backend/app/api/v1/__init__.py backend/tests/unit/test_playlist_generator_api.py frontend/src/api/client.ts
git commit -m "feat(api): add POST /api/v1/playlist/generate endpoint + frontend client"
```

---

### Task 15: Frontend — add "生成歌单" entry point

**Files:**
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Add a "生成歌单" button in the chat input area**

In `App.tsx`, find the `<div className="chat-input-row">` section. Add a new button after the Send button:

```tsx
            <button
              type="button"
              style={{ background: '#7c5cfc' }}
              disabled={!chatPendingInput.trim() || chatIsLoading}
              onClick={async () => {
                if (!chatPendingInput.trim()) return
                // Call playlist generation API
                try {
                  const result = await apiClient.generatePlaylist(chatPendingInput.trim())
                  alert(`✅ 歌单已创建：${result.name}\n${result.external_url}`)
                } catch (error) {
                  setPlaylistGenError(error instanceof Error ? error.message : '生成失败')
                }
              }}
            >
              生成歌单
            </button>
```

Add import for `apiClient` at the top — it's already imported.

Add state for error display. Near the other `useState` declarations:

```typescript
const [playlistGenError, setPlaylistGenError] = useState<string | null>(null)
```

Add `playlistGenError` to the error display section (the status.error div at the bottom):

```tsx
      {(authError || chatError || playbackError || recommendationError || lyricsError || playlistError || playlistGenError) && (
        <div className="status error">{authError || chatError || playbackError || recommendationError || lyricsError || playlistError || playlistGenError}</div>
      )}
```

- [ ] **Step 2: Run typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit
```

Expected: No errors.

- [ ] **Step 3: Commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git add frontend/src/App.tsx
git commit -m "feat(ui): add playlist generation button in chat input area"
```

---

### Task 16: Final verification

- [ ] **Step 1: Run all backend tests**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
.venv/bin/python -m pytest backend/tests/unit/ -v --tb=short 2>&1 | tail -30
```

Expected: All tests pass (including new ones).

- [ ] **Step 2: Run all frontend tests**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx vitest run 2>&1 | tail -15
```

Expected: All tests pass.

- [ ] **Step 3: Frontend typecheck**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic/frontend
npx tsc --noEmit
```

Expected: No errors.

- [ ] **Step 4: Final commit**

```bash
cd /Users/brilliant751/Desktop/TongJi/AgentMusic
git status
```
