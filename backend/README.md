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
