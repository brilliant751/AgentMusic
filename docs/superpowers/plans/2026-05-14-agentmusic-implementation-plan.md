# AgentMusic MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a working MVP skeleton and first end-to-end flow for AgentMusic based on the approved FastAPI + Semantic Kernel + SQLite + WebSocket + React(Zustand) architecture.

**Architecture:** Build backend first as contract source-of-truth, then integrate frontend against stable REST/WS schemas. Use strict module boundaries (`auth`, `agent`, `music`, `realtime`, `repositories`) so MVP remains monolithic but split-ready for future service extraction.

**Tech Stack:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy + SQLite, Semantic Kernel (Python), React + TypeScript, Zustand, Vitest/RTL, Playwright.

---

## 1. Scope and Milestones

### M1 - Backend Foundation
- Project scaffold, settings, logging, request id middleware
- SQLite models and migration baseline
- Session + cookie auth plumbing

### M2 - Core Contracts
- Implement P1 REST endpoints with validation + unified error envelope
- Implement `/ws` subscription + event push skeleton
- Add mocked `music` adapter for offline local dev

### M3 - Agent + Playback Closed Loop
- `POST /agent/command` function-calling orchestration (whitelisted tools only)
- Playback control and queue APIs connected to `music` service layer
- Recommendation history persistence

### M4 - Frontend Integration
- 4-panel page layout + bottom control bar
- Zustand stores aligned to backend contracts
- REST + WS integration for playback/agent/lyrics streams

### M5 - Verification and Hardening
- Backend unit/integration coverage for critical flows
- Frontend unit coverage for stores/components
- 3 core E2E scenarios and DoD checklist verification

## 2. File Structure Plan

### Backend (new)
- `backend/app/main.py` - FastAPI bootstrap, routers, middleware, startup
- `backend/app/core/config.py` - env config and feature flags
- `backend/app/core/errors.py` - domain errors and error-code mapping
- `backend/app/core/logging.py` - structured logging setup
- `backend/app/db/models.py` - SQLAlchemy models
- `backend/app/db/session.py` - DB engine and session factory
- `backend/app/repositories/*.py` - persistence boundary
- `backend/app/modules/auth/*.py` - OAuth/session handlers
- `backend/app/modules/agent/*.py` - command orchestration
- `backend/app/modules/music/*.py` - Spotify adapter + fallback mock
- `backend/app/modules/realtime/*.py` - WS manager and event dispatch
- `backend/app/api/v1/*.py` - REST routers by domain
- `backend/tests/unit/*` and `backend/tests/integration/*`

### Frontend (new)
- `frontend/src/app/AppShell.tsx` - 3-column + bottom bar composition
- `frontend/src/stores/*.ts` - Zustand stores
- `frontend/src/api/client.ts` - REST client and error normalization
- `frontend/src/realtime/wsClient.ts` - WS client
- `frontend/src/components/*` - panels and control bar
- `frontend/tests/unit/*` and `frontend/tests/e2e/*`

### Docs and config
- `docs/superpowers/contracts/2026-05-14-agentmusic-api-contract.md`
- `.env.example`
- `README.md`

## 3. Task Breakdown

### Task 1: Initialize backend project skeleton
**Files:** create backend root + `backend/app/main.py`, `backend/pyproject.toml`, `backend/.env.example`

- [ ] Create Python project and dependency manifest.
- [ ] Add FastAPI app bootstrap and health endpoint.
- [ ] Add startup command and local run instructions.
- [ ] Commit.

### Task 2: Add config, logging, error envelope, request-id middleware
**Files:** `backend/app/core/config.py`, `backend/app/core/errors.py`, `backend/app/main.py`

- [ ] Implement central config loading (`SPOTIFY_*`, `GLM_*`, `SESSION_*`, `DATABASE_URL`).
- [ ] Implement global exception handler returning:
  - `{ "error": { "code": "...", "message": "...", "requestId": "..." } }`
- [ ] Add request-id middleware and bind to logs.
- [ ] Commit.

### Task 3: Implement DB models and repositories
**Files:** `backend/app/db/models.py`, `backend/app/repositories/*`, migration baseline

- [ ] Define tables: `sessions`, `spotify_tokens`, `chat_history`, `recommendation_sets`, `user_preferences`.
- [ ] Implement repository interfaces + SQLite implementations.
- [ ] Add migration script and bootstrap command.
- [ ] Commit.

### Task 4: Implement auth endpoints and session flow
**Files:** `backend/app/modules/auth/*`, `backend/app/api/v1/auth.py`

- [ ] `POST /api/v1/auth/login` returns `authorizeUrl`.
- [ ] `GET /api/v1/auth/callback` creates session + HttpOnly cookie + redirect.
- [ ] `GET /api/v1/me` returns user/auth state.
- [ ] Add scope-missing mapping to explicit error code.
- [ ] Commit.

### Task 5: Implement playback + queue endpoints
**Files:** `backend/app/modules/music/*`, `backend/app/api/v1/playback.py`, `backend/app/api/v1/queue.py`

- [ ] Add `music` service interface and mock adapter.
- [ ] Implement: `/playback/state`, `/playback/control`, `/queue`, `/queue/items` (add/delete/clear).
- [ ] Enforce parameter validation and idempotency guard for write ops.
- [ ] Commit.

### Task 6: Implement recommendation history + lyrics endpoint
**Files:** `backend/app/api/v1/recommendations.py`, `backend/app/api/v1/lyrics.py`

- [ ] Implement recommendation history CRUD needed by spec.
- [ ] Implement `GET /lyrics/current` with line-index payload.
- [ ] Persist and retrieve recommendation sets from repository.
- [ ] Commit.

### Task 7: Implement WebSocket channel subscription and events
**Files:** `backend/app/modules/realtime/*`, `backend/app/api/v1/ws.py`

- [ ] Implement `/ws` handshake + subscribe message handling.
- [ ] Implement server events: `playback.updated`, `agent.step`, `agent.final`, `lyrics.line_changed`, `system.error`.
- [ ] Add heartbeat/ping and stale-connection cleanup.
- [ ] Commit.

### Task 8: Implement agent command orchestration
**Files:** `backend/app/modules/agent/*`, `backend/app/api/v1/agent.py`

- [ ] Implement `POST /agent/command` with Semantic Kernel function-calling.
- [ ] Register only whitelist tools from spec.
- [ ] Emit step/final events to WS channel during execution.
- [ ] Persist chat history and recommendation outputs.
- [ ] Commit.

### Task 9: Frontend shell and Zustand stores
**Files:** `frontend/src/app/AppShell.tsx`, `frontend/src/stores/*`

- [ ] Build 4-area layout: history/chat+playlist/now-playing/control-bar.
- [ ] Implement stores: `useAuthStore`, `usePlaybackStore`, `useChatStore`, `useRecommendationStore`, `useLyricsStore`.
- [ ] Wire basic loading/error states and unified toast.
- [ ] Commit.

### Task 10: Frontend REST + WS integration
**Files:** `frontend/src/api/client.ts`, `frontend/src/realtime/wsClient.ts`, components

- [ ] Implement REST client for P1 endpoints.
- [ ] Implement WS client with channel subscribe and event routing to stores.
- [ ] Implement key interactions: chat send, control action, seek commit+rollback, lyric line highlight.
- [ ] Commit.

### Task 11: Voice dictation and graceful degradation
**Files:** chat input component and feature flag config

- [ ] Integrate Web Speech API for dictation-only mode.
- [ ] Hide mic control when browser unsupported.
- [ ] Ensure text input fallback always available.
- [ ] Commit.

### Task 12: Test and acceptance run
**Files:** `backend/tests/*`, `frontend/tests/*`, `frontend/tests/e2e/*`, `README.md`

- [ ] Backend unit tests: validation, error mapping, token/session refresh.
- [ ] Backend integration tests: agent loop, playback loop, history persistence.
- [ ] Frontend unit tests: store actions and core component behavior.
- [ ] E2E: login/playback, chat-next-track, recommendation-history-replay.
- [ ] Run DoD checklist and capture results in README.
- [ ] Commit release-candidate baseline.

## 4. Dependencies and Sequence

1. Backend tasks 1-8 are hard dependencies for frontend integration.
2. Task 7 (WS) should complete before task 10.
3. Task 11 can run in parallel after task 9.
4. Task 12 starts only after tasks 8-11 are complete.

## 5. Risk and Rollback

- Spotify scope/rate-limit risk: keep mock adapter and feature flag to run local demo without external dependency.
- Agent instability risk: enforce whitelist + max iteration + timeout/circuit-breaker.
- WS stability risk: add ping/cleanup and backpressure-safe broadcast.
- Rollback strategy: keep each milestone in separate commits; if regression appears, revert milestone-level commit and continue from previous green state.

## 6. Definition of Done Mapping

- P1 feature demo-ready: tasks 4-10 complete.
- Voice dictation or fallback: task 11 complete.
- 30x playback stability + 30min WS stability: task 12 reliability run.
- API coverage >= 70% and 3 E2E pass: task 12 quality gates.

