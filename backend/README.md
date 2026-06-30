# Backend

FastAPI backend for AgentMusic.

## Run locally

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8989 --reload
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

## Real integrations

- Spotify OAuth callback now performs real token exchange and stores tokens in `spotify_tokens`.
- Music playback and queue can run against Spotify Web API when `MUSIC_PROVIDER=spotify`.
- Agent planner can run GLM via z.ai official SDK when `AGENT_PROVIDER=glm`, with fallback order `zhipu -> Agnes -> rule`.
- Lyrics endpoint fetches synced lyrics from LRCLIB using current Spotify track.
- Recommendations can be generated from Spotify recommendation APIs.

Use `.env.example` as required configuration checklist.
