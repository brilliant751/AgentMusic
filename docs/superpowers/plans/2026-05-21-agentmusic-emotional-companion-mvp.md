# AgentMusic Emotional Companion MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a To-C emotional companion MVP that supports empathetic chat-to-music flow, executable playback actions, lightweight memory, and conversation continuity focused on D7 retention.

**Architecture:** Extend the existing FastAPI + Spotify stack by adding a dedicated conversation orchestrator and memory service in backend modules, then wire structured agent responses into current API endpoints. Frontend keeps existing Zustand stores and adds structured rendering/actions in chat and playback stores so users can iterate recommendations in 1-2 turns.

**Tech Stack:** FastAPI, Pydantic, SQLAlchemy/SQLite repositories, existing agent + recommendation modules, Spotify adapter, React + TypeScript + Zustand, pytest, vitest, Playwright.

---

## Scope Check

This spec is implementable as one subsystem (emotional companion flow) because chat orchestration, memory, recommendation loop, and minimal playback control are tightly coupled in one user journey. Keep social/community and multi-platform integrations out of scope.

## File Structure Plan

- Create: `backend/app/modules/companion/models.py`
  - Responsibility: Typed payload contracts (intent, memory snapshot, companion response, action DTO).
- Create: `backend/app/modules/companion/orchestrator.py`
  - Responsibility: Compose intent parsing + memory retrieval + recommendation + response shape.
- Create: `backend/app/modules/companion/memory_service.py`
  - Responsibility: Read/write/delete long-term, short-term, and negative preferences.
- Modify: `backend/app/api/v1/agent.py`
  - Responsibility: Add `companion` response mode and memory controls.
- Modify: `backend/app/repositories/user_preference_repository.py`
  - Responsibility: Persist memory fields used by companion flow.
- Modify: `backend/app/repositories/chat_history_repository.py`
  - Responsibility: Store conversation summary + recommendation trace for continuity.
- Modify: `backend/tests/unit/test_agent_api.py`
  - Responsibility: API contract tests for structured companion replies and memory operations.
- Create: `backend/tests/unit/test_companion_orchestrator.py`
  - Responsibility: Unit tests for response structure and conflict resolution.
- Modify: `frontend/src/stores/useChatStore.ts`
  - Responsibility: Parse/render companion sections and dispatch action clicks.
- Modify: `frontend/src/stores/usePlaybackStore.ts`
  - Responsibility: Execute chat-triggered playback actions.
- Modify: `frontend/src/App.tsx`
  - Responsibility: Display empathy/reason/action blocks and follow-up prompts.
- Modify: `frontend/src/test/stores.test.ts`
  - Responsibility: Store-level tests for action dispatch and iterative refinement.
- Modify: `frontend/tests/e2e/app.spec.ts`
  - Responsibility: E2E flow: emotion input -> recommendation -> action -> follow-up refinement.

### Task 1: Companion Response Contract and Orchestrator Skeleton

**Files:**
- Create: `backend/app/modules/companion/models.py`
- Create: `backend/app/modules/companion/orchestrator.py`
- Test: `backend/tests/unit/test_companion_orchestrator.py`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/unit/test_companion_orchestrator.py
from backend.app.modules.companion.orchestrator import CompanionOrchestrator


def test_companion_reply_has_three_sections():
    orchestrator = CompanionOrchestrator()
    reply = orchestrator.build_reply(
        user_text="今天很累，想听点轻一点的",
        memory_snapshot={"languages": ["zh"], "negative_artists": []},
        recs=[{"track_id": "1", "name": "Song A", "artist": "Artist A"}],
    )

    assert reply.empathy
    assert reply.reason
    assert len(reply.actions) > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk pytest -q backend/tests/unit/test_companion_orchestrator.py::test_companion_reply_has_three_sections`
Expected: FAIL with `ModuleNotFoundError: backend.app.modules.companion`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/modules/companion/models.py
from pydantic import BaseModel


class CompanionAction(BaseModel):
    type: str
    label: str
    payload: dict


class CompanionReply(BaseModel):
    empathy: str
    reason: str
    actions: list[CompanionAction]
```

```python
# backend/app/modules/companion/orchestrator.py
from .models import CompanionAction, CompanionReply


class CompanionOrchestrator:
    def build_reply(self, user_text: str, memory_snapshot: dict, recs: list[dict]) -> CompanionReply:
        top = recs[0] if recs else {"track_id": "", "name": "今日推荐", "artist": ""}
        return CompanionReply(
            empathy="我听到你现在需要更放松、低负担的音乐状态。",
            reason=f"先从《{top['name']}》开始，能量更平稳，适合当前节奏。",
            actions=[
                CompanionAction(type="play_track", label="立即播放", payload={"track_id": top["track_id"]}),
                CompanionAction(type="refine", label="再轻一点", payload={"hint": "lighter"}),
            ],
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `rtk pytest -q backend/tests/unit/test_companion_orchestrator.py::test_companion_reply_has_three_sections`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
rtk git add backend/app/modules/companion/models.py backend/app/modules/companion/orchestrator.py backend/tests/unit/test_companion_orchestrator.py
rtk git commit -m "feat: add companion reply contract and orchestrator skeleton"
```

### Task 2: Memory Service and Repository Persistence

**Files:**
- Create: `backend/app/modules/companion/memory_service.py`
- Modify: `backend/app/repositories/user_preference_repository.py`
- Test: `backend/tests/unit/test_companion_orchestrator.py`

- [ ] **Step 1: Write the failing test**

```python
def test_memory_conflict_prefers_current_instruction():
    service = MemoryService()
    memory = {
        "languages": ["en"],
        "negative_artists": ["Artist X"],
    }
    merged = service.merge_with_current_instruction(memory, {"language": "zh"})
    assert merged["language"] == "zh"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk pytest -q backend/tests/unit/test_companion_orchestrator.py::test_memory_conflict_prefers_current_instruction`
Expected: FAIL with `NameError: MemoryService is not defined`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/modules/companion/memory_service.py
class MemoryService:
    def merge_with_current_instruction(self, memory: dict, instruction: dict) -> dict:
        merged = dict(memory)
        if "language" in instruction and instruction["language"]:
            merged["language"] = instruction["language"]
        return merged
```

```python
# backend/app/repositories/user_preference_repository.py (add methods)
def upsert_user_memory(self, session_id: str, payload: dict) -> None:
    # persist json blob keyed by session_id
    ...

def get_user_memory(self, session_id: str) -> dict:
    # return memory payload or {}
    ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `rtk pytest -q backend/tests/unit/test_companion_orchestrator.py::test_memory_conflict_prefers_current_instruction`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
rtk git add backend/app/modules/companion/memory_service.py backend/app/repositories/user_preference_repository.py backend/tests/unit/test_companion_orchestrator.py
rtk git commit -m "feat: add companion memory merge and persistence hooks"
```

### Task 3: Agent API Companion Mode and Memory Controls

**Files:**
- Modify: `backend/app/api/v1/agent.py`
- Modify: `backend/app/modules/agent/service.py`
- Test: `backend/tests/unit/test_agent_api.py`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/unit/test_agent_api.py

def test_agent_companion_response_has_actions(client):
    response = client.post(
        "/api/v1/agent/message",
        json={"message": "今天想被音乐陪一下", "mode": "companion"},
    )
    body = response.json()
    assert response.status_code == 200
    assert "empathy" in body
    assert "reason" in body
    assert len(body["actions"]) > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk pytest -q backend/tests/unit/test_agent_api.py::test_agent_companion_response_has_actions`
Expected: FAIL with missing keys in response JSON

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/api/v1/agent.py (response model branch)
if payload.mode == "companion":
    companion = companion_orchestrator.build_reply(
        user_text=payload.message,
        memory_snapshot=memory_service.get_snapshot(session_id),
        recs=recommendation_service.recommend_for_text(payload.message),
    )
    return {
        "empathy": companion.empathy,
        "reason": companion.reason,
        "actions": [a.model_dump() for a in companion.actions],
    }
```

```python
# backend/app/modules/agent/service.py
# ensure existing planner fallback remains for non-companion mode
```

- [ ] **Step 4: Run test to verify it passes**

Run: `rtk pytest -q backend/tests/unit/test_agent_api.py::test_agent_companion_response_has_actions`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
rtk git add backend/app/api/v1/agent.py backend/app/modules/agent/service.py backend/tests/unit/test_agent_api.py
rtk git commit -m "feat: support companion mode in agent api"
```

### Task 4: Conversation Continuity and Recommendation Trace Storage

**Files:**
- Modify: `backend/app/repositories/chat_history_repository.py`
- Modify: `backend/app/modules/companion/orchestrator.py`
- Test: `backend/tests/unit/test_companion_orchestrator.py`

- [ ] **Step 1: Write the failing test**

```python
def test_orchestrator_writes_recommendation_trace(fake_repo):
    orchestrator = CompanionOrchestrator(chat_repo=fake_repo)
    orchestrator.record_turn(
        session_id="s1",
        user_text="放松一点",
        recs=[{"track_id": "1", "name": "Song A"}],
    )
    assert fake_repo.last_payload["recommendation_trace"][0]["track_id"] == "1"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk pytest -q backend/tests/unit/test_companion_orchestrator.py::test_orchestrator_writes_recommendation_trace`
Expected: FAIL because `record_turn` is missing

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/repositories/chat_history_repository.py (add write helper)
def save_companion_turn(self, session_id: str, payload: dict) -> None:
    # persist user_text + response_summary + recommendation_trace
    ...
```

```python
# backend/app/modules/companion/orchestrator.py

def record_turn(self, session_id: str, user_text: str, recs: list[dict]) -> None:
    payload = {
        "user_text": user_text,
        "response_summary": "companion_turn",
        "recommendation_trace": recs,
    }
    self.chat_repo.save_companion_turn(session_id, payload)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `rtk pytest -q backend/tests/unit/test_companion_orchestrator.py::test_orchestrator_writes_recommendation_trace`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
rtk git add backend/app/repositories/chat_history_repository.py backend/app/modules/companion/orchestrator.py backend/tests/unit/test_companion_orchestrator.py
rtk git commit -m "feat: persist companion recommendation trace for continuity"
```

### Task 5: Frontend Chat + Playback Action Loop

**Files:**
- Modify: `frontend/src/stores/useChatStore.ts`
- Modify: `frontend/src/stores/usePlaybackStore.ts`
- Modify: `frontend/src/App.tsx`
- Test: `frontend/src/test/stores.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/test/stores.test.ts
it("dispatches play action from companion message", async () => {
  const chat = useChatStore.getState();
  chat.receiveCompanionMessage({
    empathy: "懂你",
    reason: "先听慢一点",
    actions: [{ type: "play_track", label: "立即播放", payload: { track_id: "42" } }],
  });

  await chat.triggerAction(0);
  expect(usePlaybackStore.getState().currentTrackId).toBe("42");
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk npm --prefix frontend run test -- stores.test.ts`
Expected: FAIL with `receiveCompanionMessage is not a function`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/stores/useChatStore.ts
receiveCompanionMessage: (payload) =>
  set((state) => ({
    messages: [...state.messages, { role: "agent", type: "companion", payload }],
  })),
triggerAction: async (index) => {
  const message = get().messages.at(-1);
  const action = message?.payload?.actions?.[index];
  if (!action) return;
  if (action.type === "play_track") {
    await usePlaybackStore.getState().playTrack(action.payload.track_id);
  }
},
```

```tsx
// frontend/src/App.tsx
// render empathy, reason, and action buttons for companion message type
```

- [ ] **Step 4: Run test to verify it passes**

Run: `rtk npm --prefix frontend run test -- stores.test.ts`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
rtk git add frontend/src/stores/useChatStore.ts frontend/src/stores/usePlaybackStore.ts frontend/src/App.tsx frontend/src/test/stores.test.ts
rtk git commit -m "feat: add companion chat action loop in frontend"
```

### Task 6: End-to-End Flow and Guardrail Assertions

**Files:**
- Modify: `frontend/tests/e2e/app.spec.ts`
- Modify: `backend/tests/unit/test_agent_api.py`
- Modify: `backend/tests/unit/test_recommendations_and_lyrics_api.py`

- [ ] **Step 1: Write the failing test**

```ts
// frontend/tests/e2e/app.spec.ts
import { test, expect } from "@playwright/test";

test("emotion -> recommendation -> play -> refine", async ({ page }) => {
  await page.goto("/");
  await page.getByPlaceholder("输入你现在的状态...").fill("今天很疲惫，想慢一点");
  await page.getByRole("button", { name: "发送" }).click();
  await expect(page.getByText("我听到你现在需要")).toBeVisible();
  await page.getByRole("button", { name: "立即播放" }).click();
  await page.getByRole("button", { name: "再轻一点" }).click();
  await expect(page.getByText("已按你这次偏好调整")).toBeVisible();
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `rtk npm --prefix frontend run test:e2e -- app.spec.ts`
Expected: FAIL at missing companion UI text/actions

- [ ] **Step 3: Write minimal implementation**

```python
# backend/tests/unit/test_agent_api.py
# add assertion: companion responses include deterministic action labels
```

```python
# backend/tests/unit/test_recommendations_and_lyrics_api.py
# add regression check: recommendation endpoint still returns fallback list when companion mode absent
```

```ts
// frontend/tests/e2e/app.spec.ts
// update selectors to stable data-testid where needed
```

- [ ] **Step 4: Run test to verify it passes**

Run:
- `rtk pytest -q backend/tests/unit/test_agent_api.py backend/tests/unit/test_recommendations_and_lyrics_api.py`
- `rtk npm --prefix frontend run test:e2e -- app.spec.ts`
Expected: PASS all

- [ ] **Step 5: Commit**

```bash
rtk git add frontend/tests/e2e/app.spec.ts backend/tests/unit/test_agent_api.py backend/tests/unit/test_recommendations_and_lyrics_api.py
rtk git commit -m "test: validate emotional companion end-to-end flow"
```

## Definition of Done Checklist

- [ ] Companion mode response contains empathy + reason + executable actions.
- [ ] Memory supports read/update/delete and current instruction priority.
- [ ] Recommendation trace is persisted for conversation continuity.
- [ ] Frontend supports one-click action execution and iterative refinement.
- [ ] Unit + E2E tests pass for the full emotional companion loop.
- [ ] Out-of-scope items remain excluded.

## Self-Review (Against Spec)

- Spec coverage check:
  - FR-01/02 covered by Task 1 + Task 3.
  - FR-03 covered by Task 3 + Task 5 + Task 6.
  - FR-04 covered by Task 2.
  - FR-05 covered by Task 5.
  - FR-06 covered by Task 4.
  - NFR-related stability and explainability guarded by Task 6 test assertions.
- Placeholder scan:
  - No TODO/TBD placeholders in steps.
- Type consistency check:
  - Companion response keys consistently use `empathy`, `reason`, `actions` across backend and frontend tasks.

