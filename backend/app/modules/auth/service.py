from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import Lock
from urllib.parse import urlencode
from uuid import uuid4

from app.core.errors import AppError
from app.modules.spotify_client import spotify_client
from app.repositories.session_repository import SessionRecord, SQLiteSessionRepository
from app.repositories.spotify_token_repository import SpotifyTokenRecord, SQLiteSpotifyTokenRepository


@dataclass(frozen=True)
class PendingAuth:
    state: str
    code_verifier: str
    created_at: datetime


@dataclass(frozen=True)
class CallbackResult:
    session_id: str
    user_id: str


class AuthService:
    def __init__(self) -> None:
        self._pending: dict[str, PendingAuth] = {}
        self._lock = Lock()
        self._pending_ttl = timedelta(minutes=10)

    def build_authorize_url(self) -> tuple[str, str]:
        authorize_url = os.getenv("SPOTIFY_AUTHORIZE_URL", "https://accounts.spotify.com/authorize")
        client_id = os.getenv("SPOTIFY_CLIENT_ID", "")
        redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/callback")
        scope = os.getenv("SPOTIFY_SCOPE", "")

        if not client_id:
            raise AppError(code="SPOTIFY_CLIENT_CONFIG_MISSING", message="Spotify client id is not configured", status_code=500)

        state = secrets.token_urlsafe(24)
        code_verifier = secrets.token_urlsafe(64)
        code_challenge = _pkce_challenge(code_verifier)

        with self._lock:
            self._cleanup_expired_locked()
            self._pending[state] = PendingAuth(
                state=state,
                code_verifier=code_verifier,
                created_at=datetime.utcnow(),
            )

        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "state": state,
            "code_challenge_method": "S256",
            "code_challenge": code_challenge,
        }
        if scope:
            params["scope"] = scope

        return f"{authorize_url}?{urlencode(params)}", state

    def handle_callback(self, *, state: str, code: str | None, scope: str | None, db) -> CallbackResult:
        if not code:
            raise AppError(code="SPOTIFY_AUTH_CODE_MISSING", message="Spotify auth code is missing")

        with self._lock:
            self._cleanup_expired_locked()
            pending = self._pending.pop(state, None)

        if pending is None:
            raise AppError(code="SPOTIFY_AUTH_STATE_INVALID", message="Spotify auth state is invalid")

        token = spotify_client.exchange_code_for_token(code=code, code_verifier=pending.code_verifier)
        required_scope = os.getenv("SPOTIFY_SCOPE", "")
        if required_scope:
            granted_scope = token.scope or scope or ""
            if granted_scope.strip():
                require_scopes(granted_scope, required_scope.split(" "))
        profile = spotify_client.get_current_user_profile(token.access_token)
        user_id = str(profile.get("id") or "")
        if not user_id:
            raise AppError(code="SPOTIFY_PROFILE_INVALID", message="Spotify user profile missing id", status_code=502)

        token_repo = SQLiteSpotifyTokenRepository(db)
        token_repo.upsert(
            SpotifyTokenRecord(
                user_id=user_id,
                access_token=token.access_token,
                refresh_token=token.refresh_token,
                expires_at=token.expires_at,
                scope=token.scope,
            )
        )

        session_id = str(uuid4())
        session_repo = SQLiteSessionRepository(db)
        session_repo.create(
            SessionRecord(
                id=session_id,
                user_id=user_id,
                started_at=datetime.utcnow(),
                ended_at=None,
                metadata_json=json.dumps({"provider": "spotify", "mode": "real"}),
            )
        )

        return CallbackResult(session_id=session_id, user_id=user_id)

    def _cleanup_expired_locked(self) -> None:
        now = datetime.utcnow()
        expired_states = [
            state
            for state, pending in self._pending.items()
            if now - pending.created_at > self._pending_ttl
        ]
        for expired_state in expired_states:
            self._pending.pop(expired_state, None)


def require_scopes(granted_scope: str, required_scopes: list[str]) -> None:
    granted = set(filter(None, granted_scope.split(" ")))
    missing = [scope for scope in required_scopes if scope and scope not in granted]
    if missing:
        raise AppError(
            code="SPOTIFY_SCOPE_MISSING",
            message=f"Required Spotify scopes missing: {', '.join(missing)}",
        )


def _pkce_challenge(code_verifier: str) -> str:
    digest = hashlib.sha256(code_verifier.encode("utf-8")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("utf-8")
    return challenge.rstrip("=")


auth_service = AuthService()
