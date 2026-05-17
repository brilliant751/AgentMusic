# Backend

Minimal FastAPI backend service.

## Run locally

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e .
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Health check

```bash
curl http://127.0.0.1:8000/health
```

## Initialize SQLite tables

```bash
cd backend
python -m app.db.init_db --database-url sqlite:///./agentmusic.db
```

## Run tests

```bash
cd backend
pytest -q
```

## Latest verification snapshot (2026-05-17)

- Command: `cd backend && pytest -q`
- Result: `34 passed, 20 warnings in 0.83s`
- Notes:
  - Warnings are deprecations (`datetime.utcnow` and Starlette 422 constant rename).
  - No test failures.

## Current scope status

- Backend MVP tasks through agent/websocket flow are implemented and covered by unit tests.
- Frontend tasks are not started in this repository yet (`frontend/` directory is missing).
