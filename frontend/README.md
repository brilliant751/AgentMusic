# Frontend

AgentMusic frontend MVP built with React + TypeScript + Vite + Zustand.

## Run locally

```bash
cd frontend
npm install
npm run dev
```

## Quality commands

```bash
cd frontend
npm run test
npm run typecheck
npm run build
```

## Latest verification snapshot (2026-05-17)

- `npm run test` -> `3 files, 15 tests passed`
- `npm run typecheck` -> passed
- `npm run build` -> passed

## MVP coverage

- 4-area shell layout: history / chat+playlist / now-playing / control-bar
- Zustand stores: auth, playback, chat, recommendation, lyrics
- REST client + WS client integration
- Chat command send, playback control, seek rollback, realtime lyrics line highlight
- Speech dictation input with unsupported-browser fallback
