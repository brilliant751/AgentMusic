from datetime import datetime, timedelta
from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.db.init_db import init_db
from app.main import app


client = TestClient(app)


def test_login_returns_authorize_url_and_state(monkeypatch) -> None:
    monkeypatch.setenv("SPOTIFY_AUTHORIZE_URL", "https://accounts.spotify.com/authorize")
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "client-123")
    monkeypatch.setenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/callback")
    monkeypatch.setenv("SPOTIFY_SCOPE", "user-read-email")

    response = client.post("/api/v1/auth/login")

    assert response.status_code == 200
    payload = response.json()
    assert payload["state"]
    assert "authorizeUrl" in payload
    assert "client_id=client-123" in payload["authorizeUrl"]
    assert "code_challenge_method=S256" in payload["authorizeUrl"]


def test_callback_sets_cookie_and_redirect(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "auth_callback.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("SESSION_COOKIE_NAME", "agentmusic_session")
    monkeypatch.setenv("FRONTEND_REDIRECT_URL", "http://127.0.0.1:5173/auth/callback")
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "client-123")
    monkeypatch.setenv("SPOTIFY_SCOPE", "user-read-email")

    class _Token:
        access_token = "acc"
        refresh_token = "ref"
        expires_at = datetime.utcnow() + timedelta(hours=1)
        scope = "user-read-email"

    monkeypatch.setattr("app.modules.auth.service.spotify_client.exchange_code_for_token", lambda **_: _Token())
    monkeypatch.setattr("app.modules.auth.service.spotify_client.get_current_user_profile", lambda *_: {"id": "spotify-user-1"})

    login_response = client.post("/api/v1/auth/login")
    state = login_response.json()["state"]

    response = client.get(
        "/api/v1/auth/callback",
        params={"state": state, "code": "placeholder-auth-code", "scope": "user-read-email"},
        follow_redirects=False,
    )

    assert response.status_code == 302
    assert response.headers["location"] == "http://127.0.0.1:5173/auth/callback"
    set_cookie = response.headers.get("set-cookie", "")
    assert "agentmusic_session=" in set_cookie
    assert "HttpOnly" in set_cookie


def test_me_unauthorized_error_envelope() -> None:
    client.cookies.clear()
    response = client.get("/api/v1/me")

    assert response.status_code == 401
    payload = response.json()
    assert payload["error"]["code"] == "UNAUTHORIZED_SESSION"
    assert payload["error"]["message"]
    assert payload["error"]["requestId"]


def test_callback_scope_missing_returns_expected_error(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "auth_scope_missing.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("SPOTIFY_SCOPE", "user-read-email playlist-read-private")
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "client-123")

    class _Token:
        access_token = "acc"
        refresh_token = "ref"
        expires_at = datetime.utcnow() + timedelta(hours=1)
        scope = "user-read-email"

    monkeypatch.setattr("app.modules.auth.service.spotify_client.exchange_code_for_token", lambda **_: _Token())
    monkeypatch.setattr("app.modules.auth.service.spotify_client.get_current_user_profile", lambda *_: {"id": "spotify-user-1"})

    login_response = client.post("/api/v1/auth/login")
    state = login_response.json()["state"]

    response = client.get(
        "/api/v1/auth/callback",
        params={"state": state, "code": "placeholder-auth-code", "scope": "user-read-email"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    payload = response.json()
    assert payload["error"]["code"] == "SPOTIFY_SCOPE_MISSING"


def test_callback_missing_code_returns_expected_error() -> None:
    response = client.get(
        "/api/v1/auth/callback",
        params={"state": "any-state"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    payload = response.json()
    assert payload["error"]["code"] == "SPOTIFY_AUTH_CODE_MISSING"


def test_callback_invalid_state_returns_expected_error(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "auth_invalid_state.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)
    monkeypatch.setenv("DATABASE_URL", database_url)

    response = client.get(
        "/api/v1/auth/callback",
        params={"state": "invalid-state", "code": "placeholder-auth-code"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    payload = response.json()
    assert payload["error"]["code"] == "SPOTIFY_AUTH_STATE_INVALID"


def test_callback_sets_secure_cookie_when_enabled(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "auth_secure_cookie.db"
    database_url = f"sqlite:///{db_path}"
    init_db(database_url)

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "client-123")
    monkeypatch.setenv("SPOTIFY_SCOPE", "user-read-email")

    class _Token:
        access_token = "acc"
        refresh_token = "ref"
        expires_at = datetime.utcnow() + timedelta(hours=1)
        scope = "user-read-email"

    monkeypatch.setattr("app.modules.auth.service.spotify_client.exchange_code_for_token", lambda **_: _Token())
    monkeypatch.setattr("app.modules.auth.service.spotify_client.get_current_user_profile", lambda *_: {"id": "spotify-user-1"})

    login_response = client.post("/api/v1/auth/login")
    state = login_response.json()["state"]

    response = client.get(
        "/api/v1/auth/callback",
        params={"state": state, "code": "placeholder-auth-code", "scope": "user-read-email"},
        follow_redirects=False,
    )

    assert response.status_code == 302
    set_cookie = response.headers.get("set-cookie", "")
    assert "Secure" in set_cookie
