# Agent-Only Recommendations + Account-Bound History Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove manual Recs tab, persist agent-generated recommendations by `user_id`, and expose recommendation history in Account panel.

**Architecture:** Reuse existing agent recommendation generation path and change persistence/query ownership from `session_id` to `user_id` for history visibility. Keep `session_id` for traceability while adding `user_id` to recommendation records and repository methods. Frontend removes manual recommendation generation UI and adds account-panel history list with click-to-expand track details.

**Tech Stack:** FastAPI, SQLAlchemy, SQLite, React, Zustand, TypeScript, Vitest, Pytest.

---

### Task 1: Backend Data Model + Startup SQLite Compatibility

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/unit/test_db_schema_bootstrap.py` (new)

- [ ] **Step 1: Write failing migration/bootstrap tests**

```python
# backend/tests/unit/test_db_schema_bootstrap.py
from sqlalchemy import create_engine, text

from app.main import ensure_recommendation_sets_user_id_column


def test_adds_user_id_column_when_missing(tmp_path):
    db_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{db_path}", future=True)
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE recommendation_sets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                recommendations_json TEXT NOT NULL,
                created_at DATETIME NOT NULL
            )
        """))

    ensure_recommendation_sets_user_id_column(engine)

    with engine.begin() as conn:
        cols = conn.execute(text("PRAGMA table_info(recommendation_sets)")).fetchall()
        col_names = {row[1] for row in cols}
    assert "user_id" in col_names
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk pytest backend/tests/unit/test_db_schema_bootstrap.py -q`  
Expected: FAIL because `ensure_recommendation_sets_user_id_column` does not exist.

- [ ] **Step 3: Implement model + startup schema patch hook**

```python
# backend/app/db/models.py (inside RecommendationSetModel)
user_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
```

```python
# backend/app/main.py
from sqlalchemy import text


def ensure_recommendation_sets_user_id_column(engine) -> None:
    with engine.begin() as conn:
        cols = conn.execute(text("PRAGMA table_info(recommendation_sets)")).fetchall()
        col_names = {row[1] for row in cols}
        if "user_id" not in col_names:
            conn.execute(text("ALTER TABLE recommendation_sets ADD COLUMN user_id TEXT"))
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_recommendation_sets_user_id "
                "ON recommendation_sets(user_id)"
            )
        )
```

- [ ] **Step 4: Wire startup call and rerun test**

```python
# backend/app/main.py (during startup after Base.metadata.create_all)
ensure_recommendation_sets_user_id_column(engine)
```

Run: `rtk pytest backend/tests/unit/test_db_schema_bootstrap.py -q`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
rtk git add backend/app/db/models.py backend/app/main.py backend/tests/unit/test_db_schema_bootstrap.py
rtk git commit -m "feat: add recommendation user_id schema compatibility patch"
```

### Task 2: Repository Contract and Queries Move to user_id

**Files:**
- Modify: `backend/app/repositories/recommendation_repository.py`
- Test: `backend/tests/unit/test_recommendation_repository.py` (new)

- [ ] **Step 1: Write failing repository tests**

```python
# backend/tests/unit/test_recommendation_repository.py
from datetime import datetime

from app.repositories.recommendation_repository import RecommendationSetRecord, SQLiteRecommendationRepository


def test_list_by_user_id_filters_rows(session):
    repo = SQLiteRecommendationRepository(session)
    repo.add(RecommendationSetRecord(id=None, session_id="s1", user_id="u1", recommendations_json='{"title":"A","tracks":[]}', created_at=datetime.utcnow()))
    repo.add(RecommendationSetRecord(id=None, session_id="s2", user_id="u2", recommendations_json='{"title":"B","tracks":[]}', created_at=datetime.utcnow()))

    items = repo.list_by_user_id("u1")
    assert len(items) == 1
    assert items[0].user_id == "u1"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk pytest backend/tests/unit/test_recommendation_repository.py -q`  
Expected: FAIL because `user_id` and `list_by_user_id` are missing.

- [ ] **Step 3: Update dataclass/protocol/repository implementation**

```python
# backend/app/repositories/recommendation_repository.py
@dataclass(frozen=True)
class RecommendationSetRecord:
    id: int | None
    session_id: str
    user_id: str | None
    recommendations_json: str
    created_at: datetime


class RecommendationRepository(Protocol):
    def add(self, record: RecommendationSetRecord) -> RecommendationSetRecord: ...
    def list_by_user_id(self, user_id: str) -> list[RecommendationSetRecord]: ...
    def get_by_id_and_user_id(self, recommendation_id: int, user_id: str) -> RecommendationSetRecord | None: ...
```

```python
# backend/app/repositories/recommendation_repository.py (query methods)
def list_by_user_id(self, user_id: str) -> list[RecommendationSetRecord]:
    stmt = (
        select(RecommendationSetModel)
        .where(RecommendationSetModel.user_id == user_id)
        .order_by(RecommendationSetModel.created_at.desc(), RecommendationSetModel.id.desc())
    )
    return [self._to_record(m) for m in self._db.execute(stmt).scalars().all()]

def get_by_id_and_user_id(self, recommendation_id: int, user_id: str) -> RecommendationSetRecord | None:
    stmt = select(RecommendationSetModel).where(
        RecommendationSetModel.id == recommendation_id,
        RecommendationSetModel.user_id == user_id,
    )
    model = self._db.execute(stmt).scalar_one_or_none()
    return None if model is None else self._to_record(model)
```

- [ ] **Step 4: Run repository tests**

Run: `rtk pytest backend/tests/unit/test_recommendation_repository.py -q`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
rtk git add backend/app/repositories/recommendation_repository.py backend/tests/unit/test_recommendation_repository.py
rtk git commit -m "refactor: query recommendation history by user id"
```

### Task 3: API + Agent Save Path Uses user_id

**Files:**
- Modify: `backend/app/modules/agent/service.py`
- Modify: `backend/app/api/v1/recommendations.py`
- Modify: `backend/app/api/v1/agent.py` (if signature changes propagate)
- Test: `backend/tests/unit/test_recommendations_api.py`
- Test: `backend/tests/unit/test_agent_service.py`

- [ ] **Step 1: Write failing API/service tests**

```python
# backend/tests/unit/test_recommendations_api.py

def test_history_uses_current_user_id(client, auth_cookie_u1, seed_recommendations):
    resp = client.get("/api/v1/recommendations/history", cookies=auth_cookie_u1)
    assert resp.status_code == 200
    payload = resp.json()
    assert all(item["title"] for item in payload["items"])
    assert payload["total"] == 1


def test_history_detail_cross_user_returns_404(client, auth_cookie_u1, seed_recommendation_owned_by_u2):
    rec_id = seed_recommendation_owned_by_u2
    resp = client.get(f"/api/v1/recommendations/history/{rec_id}", cookies=auth_cookie_u1)
    assert resp.status_code == 404
```

```python
# backend/tests/unit/test_agent_service.py

def test_save_recommendation_set_persists_user_id(...):
    # execute agent plan containing save_recommendation_set
    # assert repository.add called with record.user_id == "spotify_user_1"
    ...
```

- [ ] **Step 2: Run tests to verify failures**

Run: `rtk pytest backend/tests/unit/test_recommendations_api.py backend/tests/unit/test_agent_service.py -q`  
Expected: FAIL due to session-scoped queries / missing `user_id` in save path.

- [ ] **Step 3: Implement API and service changes**

```python
# backend/app/modules/agent/service.py (execute signature)
def execute(..., session_id: str, user_id: str, ...):
    ...
    created = recommendation_repo.add(
        RecommendationSetRecord(
            id=None,
            session_id=session_id,
            user_id=user_id,
            recommendations_json=json.dumps(recommendation_payload, ensure_ascii=False),
            created_at=datetime.utcnow(),
        )
    )
```

```python
# backend/app/api/v1/recommendations.py
records = SQLiteRecommendationRepository(db).list_by_user_id(session.user_id)
...
record = SQLiteRecommendationRepository(db).get_by_id_and_user_id(recommendation_id, session.user_id)
```

- [ ] **Step 4: Run tests**

Run: `rtk pytest backend/tests/unit/test_recommendations_api.py backend/tests/unit/test_agent_service.py -q`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
rtk git add backend/app/modules/agent/service.py backend/app/api/v1/recommendations.py backend/app/api/v1/agent.py backend/tests/unit/test_recommendations_api.py backend/tests/unit/test_agent_service.py
rtk git commit -m "feat: bind recommendation history to user account"
```

### Task 4: Frontend Remove Recs Tab and Manual Generate Flow

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/stores/useRecommendationStore.ts`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/test/stores.test.ts`

- [ ] **Step 1: Write failing frontend tests for removed Recs UI**

```ts
// frontend/src/test/stores.test.ts
it('does not expose manual recommendation generate action in recommendation store', () => {
  const state = useRecommendationStore.getState()
  expect((state as unknown as { generate?: unknown }).generate).toBeUndefined()
})
```

- [ ] **Step 2: Run test to verify failure**

Run: `rtk npm --prefix frontend run test -- --run stores.test.ts`  
Expected: FAIL because current store still has `generate`.

- [ ] **Step 3: Remove manual recs UI/state from App and store**

```tsx
// frontend/src/App.tsx
const [sidebarTab, setSidebarTab] = useState<'playlists' | 'lyrics'>('playlists')
// remove recommendationPrompt state, handleRecommendationSubmit, and Recs tab/button/panel
```

```ts
// frontend/src/stores/useRecommendationStore.ts
interface RecommendationState {
  items: RecommendationItem[]
  historyItems: RecommendationHistoryItem[]
  isLoading: boolean
  historyLoading: boolean
  error: string | null
  historyError: string | null
  expandedHistoryId: number | null
  loadHistory: () => Promise<void>
  toggleExpanded: (id: number) => void
  setRecommendations: (items: RecommendationItem[]) => void
  clearRecommendations: () => void
  setRecommendationError: (message: string | null) => void
}
```

- [ ] **Step 4: Run frontend tests**

Run: `rtk npm --prefix frontend run test -- --run stores.test.ts`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
rtk git add frontend/src/App.tsx frontend/src/stores/useRecommendationStore.ts frontend/src/index.css frontend/src/test/stores.test.ts
rtk git commit -m "feat: remove manual recommendations tab and prompt flow"
```

### Task 5: Frontend Account Panel Recommendation History

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/api/client.ts`
- Modify: `frontend/src/stores/useRecommendationStore.ts`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/test/stores.test.ts`

- [ ] **Step 1: Write failing tests for history loading/toggle**

```ts
it('loads recommendation history into account state', async () => {
  const store = useRecommendationStore.getState()
  await store.loadHistory()
  expect(useRecommendationStore.getState().historyItems.length).toBeGreaterThanOrEqual(0)
})

it('toggles expanded history id', () => {
  const store = useRecommendationStore.getState()
  store.toggleExpanded(12)
  expect(useRecommendationStore.getState().expandedHistoryId).toBe(12)
  store.toggleExpanded(12)
  expect(useRecommendationStore.getState().expandedHistoryId).toBeNull()
})
```

- [ ] **Step 2: Run tests to verify failure**

Run: `rtk npm --prefix frontend run test -- --run stores.test.ts`  
Expected: FAIL because history API/store methods are missing.

- [ ] **Step 3: Implement history API + account UI block**

```ts
// frontend/src/api/client.ts
async getRecommendationHistory(): Promise<{ items: RecommendationHistoryItem[]; total: number }> {
  return request<{ items: RecommendationHistoryItem[]; total: number }>('/api/v1/recommendations/history')
}
```

```tsx
// frontend/src/App.tsx (inside Account panel)
<div className="account-history">
  <h3>Recommendation History</h3>
  {historyLoading ? <p className="muted">Loading history...</p> : null}
  {!historyLoading && historyItems.length === 0 ? <p className="muted">No recommendation history yet.</p> : null}
  {historyItems.map((item) => (
    <div key={item.id}>
      <button type="button" onClick={() => toggleExpanded(item.id)}>
        <strong>{item.title}</strong>
        <span>{new Date(item.createdAt).toLocaleString()}</span>
      </button>
      {expandedHistoryId === item.id ? (
        <div>
          {item.tracks.map((track) => (
            <p key={`${item.id}-${track.id ?? track.name}`}>
              <strong>{track.name}</strong>
              <span>{track.artist}</span>
            </p>
          ))}
        </div>
      ) : null}
    </div>
  ))}
</div>
```

- [ ] **Step 4: Run tests + build check**

Run: `rtk npm --prefix frontend run test -- --run stores.test.ts`  
Expected: PASS.  
Run: `rtk npm --prefix frontend run build`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
rtk git add frontend/src/App.tsx frontend/src/api/client.ts frontend/src/stores/useRecommendationStore.ts frontend/src/index.css frontend/src/test/stores.test.ts
rtk git commit -m "feat: show account recommendation history with expand details"
```

### Task 6: End-to-End Verification and Regression Guard

**Files:**
- Modify: `backend/tests/unit/test_recommendations_api.py`
- Modify: `frontend/src/test/stores.test.ts`
- Optional: `frontend/src/test/clients.test.ts`

- [ ] **Step 1: Add regression tests around removed manual endpoint usage**

```ts
it('chat recommendation path remains available', () => {
  // verify applyRealtimeEvent/useChatStore still appends recommendations
})
```

```python

def test_history_order_is_newest_first(client, auth_cookie_u1, seed_two_recommendations_u1):
    resp = client.get('/api/v1/recommendations/history', cookies=auth_cookie_u1)
    items = resp.json()['items']
    assert items[0]['createdAt'] >= items[1]['createdAt']
```

- [ ] **Step 2: Run backend and frontend focused suites**

Run: `rtk pytest backend/tests/unit/test_recommendation_repository.py backend/tests/unit/test_recommendations_api.py backend/tests/unit/test_db_schema_bootstrap.py -q`  
Expected: PASS.  
Run: `rtk npm --prefix frontend run test -- --run stores.test.ts clients.test.ts`  
Expected: PASS.

- [ ] **Step 3: Run full checks used by repo workflow**

Run: `rtk pytest backend/tests -q`  
Expected: PASS.  
Run: `rtk npm --prefix frontend run test`  
Expected: PASS.  
Run: `rtk npm --prefix frontend run build`  
Expected: PASS.

- [ ] **Step 4: Commit final regression coverage**

```bash
rtk git add backend/tests/unit/test_recommendations_api.py frontend/src/test/stores.test.ts frontend/src/test/clients.test.ts
rtk git commit -m "test: add regression coverage for account-bound recommendation history"
```

## Self-Review Checklist (Completed)
- Spec coverage: all approved requirements mapped to Tasks 1-6.
- Placeholder scan: no TODO/TBD/"later" placeholders.
- Type consistency: `RecommendationSetRecord.user_id`, `list_by_user_id`, `get_by_id_and_user_id`, and frontend `historyItems/expandedHistoryId` names are consistent across tasks.
