# AgentMusic API and WebSocket Contract (MVP)

Updated: 2026-05-14  
Scope: Aligns with `docs/superpowers/specs/2026-05-14-agentmusic-design.md` (route A)

## 1. Global Conventions

- Base path: `/api/v1`
- Auth: session cookie (`HttpOnly`, `Secure` in production, `SameSite=Lax`)
- Content-Type: `application/json`
- Time format: ISO-8601 UTC
- Error envelope (all non-2xx):

```json
{
  "error": {
    "code": "SPOTIFY_SCOPE_MISSING",
    "message": "Missing required scope: user-modify-playback-state",
    "requestId": "req_abc123"
  }
}
```

## 2. Error Codes (MVP)

- `UNAUTHORIZED_SESSION`
- `SPOTIFY_SCOPE_MISSING`
- `SPOTIFY_API_ERROR`
- `VALIDATION_ERROR`
- `RESOURCE_NOT_FOUND`
- `AGENT_TOOL_NOT_ALLOWED`
- `AGENT_EXECUTION_TIMEOUT`
- `INTERNAL_ERROR`

## 3. REST Contract

## 3.1 Auth

### `POST /auth/login`
Request:
```json
{
  "redirectUri": "http://localhost:5173/auth/callback"
}
```

Response `200`:
```json
{
  "authorizeUrl": "https://accounts.spotify.com/authorize?...",
  "state": "st_123",
  "codeChallengeMethod": "S256"
}
```

### `GET /auth/callback?code=...&state=...`
Behavior:
- Validates state + PKCE verifier
- Exchanges token and stores `spotify_tokens`
- Creates session and sets cookie
- Redirects to frontend app route

### `GET /me`
Response `200`:
```json
{
  "user": {
    "id": "spotify_user_id",
    "displayName": "Alice"
  },
  "auth": {
    "connected": true,
    "scopes": ["user-read-playback-state", "user-modify-playback-state"]
  }
}
```

## 3.2 Agent

### `POST /agent/command`
Request:
```json
{
  "text": "下一首并把音量调到30%",
  "context": {
    "locale": "zh-CN"
  }
}
```

Response `200`:
```json
{
  "requestId": "req_123",
  "status": "accepted",
  "conversationId": "conv_001"
}
```

Notes:
- Step-by-step tool execution is streamed over WS as `agent.step`
- Final output is streamed as `agent.final`

## 3.3 Playback

### `GET /playback/state`
Response `200`:
```json
{
  "track": {
    "id": "track_1",
    "name": "Song A",
    "artists": ["Artist A"],
    "albumImageUrl": "https://..."
  },
  "positionMs": 45231,
  "durationMs": 210000,
  "isPlaying": true,
  "volumePercent": 42,
  "repeatMode": "off",
  "shuffle": false
}
```

### `POST /playback/control`
Request:
```json
{
  "action": "set_volume",
  "payload": {
    "volumePercent": 30
  },
  "idempotencyKey": "ctl-req-001"
}
```

Supported `action`:
- `play`
- `pause`
- `next`
- `previous`
- `seek_position`
- `set_volume`
- `set_repeat_mode`
- `set_shuffle`

Response `200`:
```json
{
  "ok": true,
  "appliedAt": "2026-05-14T11:22:33Z"
}
```

## 3.4 Queue

### `GET /queue`
Response `200`:
```json
{
  "items": [
    { "queueItemId": "q_1", "trackId": "track_2", "name": "Song B", "artists": ["Artist B"] }
  ]
}
```

### `POST /queue/items`
Request:
```json
{
  "trackId": "spotify:track:abc"
}
```
Response `200`: `{ "ok": true }`

### `DELETE /queue/items/{queueItemId}`
Response `200`: `{ "ok": true }`

### `DELETE /queue/items`
Response `200`: `{ "ok": true }`

## 3.5 Recommendation history

### `GET /recommendations/history`
Response `200`:
```json
{
  "items": [
    {
      "id": "rec_001",
      "title": "午夜电子氛围",
      "createdAt": "2026-05-14T09:00:00Z"
    }
  ]
}
```

### `POST /recommendations/history`
Request:
```json
{
  "title": "午夜电子氛围",
  "tracks": ["spotify:track:1", "spotify:track:2"],
  "prompt": "来点适合深夜专注的电子乐"
}
```
Response `200`: `{ "id": "rec_001" }`

### `GET /recommendations/history/{id}`
Response `200`:
```json
{
  "id": "rec_001",
  "title": "午夜电子氛围",
  "tracks": [
    { "trackId": "spotify:track:1", "name": "Song X", "artists": ["Artist X"] }
  ],
  "prompt": "来点适合深夜专注的电子乐"
}
```

## 3.6 Lyrics

### `GET /lyrics/current`
Response `200`:
```json
{
  "trackId": "track_1",
  "provider": "spotify_or_internal",
  "lines": [
    { "index": 0, "startMs": 0, "endMs": 2800, "text": "..." }
  ],
  "currentLineIndex": 5
}
```

## 4. WebSocket Contract

- Endpoint: `/ws`
- Client opens with existing session cookie

### 4.1 Client -> server

Subscribe:
```json
{
  "type": "subscribe",
  "channels": ["playback", "agent", "lyrics"]
}
```

Heartbeat:
```json
{
  "type": "ping",
  "ts": 1710000000
}
```

### 4.2 Server -> client

`playback.updated`
```json
{
  "type": "playback.updated",
  "data": {
    "positionMs": 12345,
    "isPlaying": true
  }
}
```

`agent.step`
```json
{
  "type": "agent.step",
  "data": {
    "requestId": "req_123",
    "stepIndex": 1,
    "toolName": "next_track",
    "status": "running"
  }
}
```

`agent.final`
```json
{
  "type": "agent.final",
  "data": {
    "requestId": "req_123",
    "text": "已切到下一首，并把音量调到30%。",
    "actions": [
      { "toolName": "next_track", "result": "ok" },
      { "toolName": "set_volume", "result": "ok" }
    ]
  }
}
```

`lyrics.line_changed`
```json
{
  "type": "lyrics.line_changed",
  "data": {
    "trackId": "track_1",
    "currentLineIndex": 6
  }
}
```

`system.error`
```json
{
  "type": "system.error",
  "data": {
    "code": "SPOTIFY_API_ERROR",
    "message": "Temporary upstream failure",
    "requestId": "req_123"
  }
}
```

## 5. Agent Tool Allowlist (enforced server-side)

- `search_tracks`
- `start_playback`
- `pause_playback`
- `next_track`
- `previous_track`
- `seek_position`
- `set_volume`
- `set_repeat_mode`
- `set_shuffle`
- `get_queue`
- `add_to_queue`
- `remove_queue_item`
- `clear_queue`
- `generate_recommendations`
- `save_recommendation_set`
- `load_recommendation_history`

## 6. Open Questions Locked for MVP

- Lyrics provider can start as mock or limited source; schema remains fixed.
- Spotify Premium/scopes are runtime requirements; missing scopes must map to `SPOTIFY_SCOPE_MISSING`.
- Voice is input-only and does not alter server contracts.

