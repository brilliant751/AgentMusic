# AgentMusic Design Spec: Remove Manual Recs Tab, Persist Agent Recommendations by Account

Date: 2026-05-21
Status: Approved in brainstorming
Scope: Frontend + backend design only (no implementation in this doc)

## 1. Background and Goal
Current behavior has two recommendation entry points:
- Manual `Recs` tab in frontend sidebar (prompt input + generate button)
- Agent chat flow that can generate and save recommendations

Target behavior:
- Remove manual recommendation prompt flow from frontend
- Recommendation generation is agent-only
- Persist generated recommendation sets bound to account (`user_id`) in SQLite
- Expose recommendation history in frontend `Account` panel

## 2. In-Scope and Out-of-Scope
In scope:
- Remove `Recs` tab UI and manual generate trigger
- Account-level recommendation persistence model (`user_id` as primary query key)
- Account panel history list (title + created time) and click-to-expand details
- API query/access checks based on `user_id`
- Backward-compatible SQLite schema evolution

Out of scope:
- New recommendation ranking logic
- Favorites/tagging/sharing for recommendation sets
- Full data backfill of legacy rows that lack `user_id`
- Deleting old recommendation APIs unless needed for safety

## 3. Architecture and Boundaries
### 3.1 Frontend
- Remove sidebar `Recs` tab and recommendation prompt form
- Keep chat-driven recommendation rendering (agent response cards)
- Add `Recommendation History` block inside `Account` panel
- History default view: `title + createdAt`
- Detail view: click row to expand tracks under that history item

### 3.2 Backend
- Keep recommendation creation in existing agent command flow
- Adjust persistence/read access to account-level key (`user_id`)
- Preserve `session_id` for traceability and compatibility

### 3.3 Data ownership
- Source of truth for persisted recommendation history: `recommendation_sets` in SQLite
- Visibility rule: current authenticated account can only read its own rows by `user_id`

## 4. Data Model and Migration Strategy
## 4.1 Table changes
Target table: `recommendation_sets`
- Add `user_id TEXT` (indexed)
- Keep existing columns (`id`, `session_id`, `recommendations_json`, `created_at`)

## 4.2 Write model
When agent saves a recommendation set, write:
- `user_id`: current authenticated Spotify account id
- `session_id`: current conversation/session id (kept)
- `recommendations_json`, `created_at`: unchanged

## 4.3 Read model
- List history: filter by `user_id`, sort by `created_at DESC, id DESC`
- Read detail: filter by `id + user_id`

## 4.4 SQLite compatibility
- New DB: created directly from updated model
- Existing DB:
  - On startup, inspect schema (`PRAGMA table_info(recommendation_sets)`)
  - If `user_id` missing, run `ALTER TABLE recommendation_sets ADD COLUMN user_id TEXT`
  - Ensure index exists: `CREATE INDEX IF NOT EXISTS ix_recommendation_sets_user_id ...`

Legacy rows without `user_id` are not shown in account history by default.

## 5. API and UI Contract
## 5.1 API behavior
Keep endpoints:
- `POST /api/v1/agent/command`
- `GET /api/v1/recommendations/history`
- `GET /api/v1/recommendations/history/{recommendation_id}`

Behavior changes:
- `/history`: query by current `user_id` instead of `session_id`
- `/history/{id}`: enforce ownership by `user_id`; return 404 on mismatch

Optional compatibility:
- `POST /api/v1/recommendations/generate` may remain for compatibility, but frontend stops using it

## 5.2 Frontend UX flow
- User opens `Account`
- Frontend loads history list once per open action
- List rows show `title` and formatted `createdAt`
- Clicking one row toggles expanded track details

States:
- Loading: `Loading history...`
- Empty: `No recommendation history yet.`
- Error: visible error message without blocking chat/playback features

## 5.3 Store changes
Recommendation store evolves from "manual generate focus" to "history + display":
- `historyItems`
- `historyLoading`, `historyError`
- `expandedHistoryId`
- `loadHistory()`, `toggleExpanded(id)`

Chat recommendation cards can remain as immediate feedback, sourced only from agent outputs.

## 6. Error Handling
Backend:
- Unauthorized history detail access returns 404
- Malformed recommendation JSON in one row should not crash the entire history response
- Schema patch failure should be explicit in logs and fail startup rather than silent partial availability

Frontend:
- History load failure does not break account panel shell
- Detail expansion failure should degrade gracefully to collapsed state

## 7. Testing Strategy
Backend tests:
- Repository filtering by `user_id`
- Detail lookup by `id + user_id`
- API history list returns only current account rows
- API detail endpoint returns 404 for cross-account access
- Agent save path persists `user_id`
- Startup migration adds missing `user_id` column and index on old SQLite

Frontend tests:
- Store `loadHistory` success/failure paths
- `toggleExpanded` behavior
- Account panel renders loading/empty/error/list states
- Clicking list item shows track details
- `Recs` tab and manual prompt form no longer render

## 8. Rollout Notes
- Non-destructive migration first
- Deploy backend before frontend if separate rollout is possible
- Monitor startup logs for one-time schema patching behavior

## 9. Acceptance Criteria
- Sidebar no longer contains manual `Recs` tab or prompt-driven generate action
- Agent-generated recommendation sets are persisted with `user_id`
- Account panel shows history rows (`title + createdAt`) for current account only
- Clicking a row reveals that set's tracks
- Cross-account history access is blocked (404)
- Existing DB can start successfully and self-patch missing `user_id` column/index
