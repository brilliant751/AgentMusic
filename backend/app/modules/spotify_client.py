from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import httpx

from app.core.errors import AppError
from app.db.session import create_session_factory
from app.repositories.spotify_token_repository import SpotifyTokenRecord, SQLiteSpotifyTokenRepository


@dataclass(frozen=True)
class SpotifyTokenExchangeResult:
    access_token: str
    refresh_token: str
    expires_at: datetime
    scope: str | None


class SpotifyClient:
    def __init__(self) -> None:
        self._accounts_base = os.getenv("SPOTIFY_ACCOUNTS_BASE_URL", "https://accounts.spotify.com")
        self._api_base = os.getenv("SPOTIFY_API_BASE_URL", "https://api.spotify.com/v1")
        self._token_url = os.getenv("SPOTIFY_TOKEN_URL", f"{self._accounts_base}/api/token")

    def exchange_code_for_token(self, *, code: str, code_verifier: str) -> SpotifyTokenExchangeResult:
        redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/callback")
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        }
        payload = self._post_token(data)
        return self._token_from_payload(payload)

    def refresh_token(self, *, refresh_token: str) -> SpotifyTokenExchangeResult:
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }
        payload = self._post_token(data)
        next_refresh = payload.get("refresh_token") or refresh_token
        token = self._token_from_payload(payload)
        return SpotifyTokenExchangeResult(
            access_token=token.access_token,
            refresh_token=str(next_refresh),
            expires_at=token.expires_at,
            scope=token.scope,
        )

    def get_current_user_profile(self, access_token: str) -> dict[str, Any]:
        return self._request_api("GET", "/me", access_token=access_token)

    def get_playback_state(self, access_token: str) -> dict[str, Any]:
        try:
            return self._request_api("GET", "/me/player", access_token=access_token)
        except AppError as exc:
            if exc.status_code == 404:
                return {}
            raise

    def control_playback(self, access_token: str, action: str, params: dict[str, Any]) -> None:
        if action == "play":
            method, path, query = "PUT", "/me/player/play", None
        elif action == "pause":
            method, path, query = "PUT", "/me/player/pause", None
        elif action == "next":
            method, path, query = "POST", "/me/player/next", None
        elif action == "previous":
            method, path, query = "POST", "/me/player/previous", None
        elif action == "seek_position":
            method, path, query = "PUT", "/me/player/seek", {"position_ms": int(params["positionMs"])}
        elif action == "set_volume":
            method, path, query = "PUT", "/me/player/volume", {"volume_percent": int(params["volumePercent"])}
        elif action == "set_repeat_mode":
            method, path, query = "PUT", "/me/player/repeat", {"state": str(params["repeatMode"])}
        elif action == "set_shuffle":
            method, path, query = "PUT", "/me/player/shuffle", {"state": bool(params["shuffle"])}
        else:
            raise AppError(code="UNSUPPORTED_PLAYBACK_ACTION", message=f"Unsupported action: {action}", status_code=400)

        self._request_api(method, path, access_token=access_token, query=query, allow_no_content=True)

    def get_queue(self, access_token: str) -> dict[str, Any]:
        payload = self._request_api("GET", "/me/player/queue", access_token=access_token)
        return {
            "currently_playing": payload.get("currently_playing"),
            "queue": payload.get("queue", []),
        }

    def add_queue_item(self, access_token: str, uri: str) -> None:
        self._request_api("POST", "/me/player/queue", access_token=access_token, query={"uri": uri}, allow_no_content=True)

    def get_recommendations(
        self,
        access_token: str,
        *,
        seed_tracks: list[str],
        seed_artists: list[str],
        seed_genres: list[str],
        limit: int = 20,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {"limit": max(1, min(limit, 100))}
        if seed_tracks:
            query["seed_tracks"] = ",".join(seed_tracks[:5])
        if seed_artists:
            query["seed_artists"] = ",".join(seed_artists[:5])
        if seed_genres:
            query["seed_genres"] = ",".join(seed_genres[:5])
        return self._request_api("GET", "/recommendations", access_token=access_token, query=query)

    def search_track(self, access_token: str, q: str, limit: int = 5) -> dict[str, Any]:
        return self._request_api(
            "GET",
            "/search",
            access_token=access_token,
            query={"q": q, "type": "track", "limit": max(1, min(limit, 50))},
        )

    def _post_token(self, data: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {self._client_credentials_b64()}",
        }

        with httpx.Client(timeout=20.0, trust_env=False) as client:
            response = client.post(self._token_url, data=data, headers=headers)

        if response.status_code >= 400:
            detail = self._safe_json(response)
            raise AppError(
                code="SPOTIFY_TOKEN_EXCHANGE_FAILED",
                message=f"Spotify token exchange failed: {detail.get('error_description') or detail.get('error') or response.text}",
                status_code=502,
            )

        return self._safe_json(response)

    def _request_api(
        self,
        method: str,
        path: str,
        *,
        access_token: str,
        query: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        allow_no_content: bool = False,
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self._api_base}{path}"
        with httpx.Client(timeout=20.0, trust_env=False) as client:
            response = client.request(method, url, params=query, json=json_body, headers=headers)

        if allow_no_content and response.status_code in (200, 202, 204):
            return {}

        if response.status_code >= 400:
            detail = self._safe_json(response)
            status = response.status_code if response.status_code in (401, 403, 404, 429) else 502
            raise AppError(
                code="SPOTIFY_API_ERROR",
                message=f"Spotify API failed ({response.status_code}): {detail.get('error', {}).get('message') or response.text}",
                status_code=status,
            )

        if response.status_code == 204:
            return {}
        return self._safe_json(response)

    @staticmethod
    def _safe_json(response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
            if isinstance(payload, dict):
                return payload
        except Exception:
            pass
        return {}

    @staticmethod
    def _token_from_payload(payload: dict[str, Any]) -> SpotifyTokenExchangeResult:
        access_token = str(payload.get("access_token") or "")
        refresh_token = str(payload.get("refresh_token") or "")
        if not access_token:
            raise AppError(code="SPOTIFY_TOKEN_INVALID", message="Spotify response missing access_token", status_code=502)

        expires_in = int(payload.get("expires_in") or 3600)
        expires_at = datetime.utcnow() + timedelta(seconds=max(60, expires_in - 30))
        return SpotifyTokenExchangeResult(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=expires_at,
            scope=payload.get("scope"),
        )

    @staticmethod
    def _client_credentials_b64() -> str:
        client_id = os.getenv("SPOTIFY_CLIENT_ID", "")
        client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "")
        if not client_id or not client_secret:
            raise AppError(
                code="SPOTIFY_CLIENT_CONFIG_MISSING",
                message="Spotify client credentials are not configured",
                status_code=500,
            )
        raw = f"{client_id}:{client_secret}".encode("utf-8")
        return base64.b64encode(raw).decode("utf-8")


spotify_client = SpotifyClient()


def get_valid_access_token(user_id: str) -> str:
    database_url = os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db")
    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        repo = SQLiteSpotifyTokenRepository(db)
        token = repo.get_by_user_id(user_id)
        if token is None:
            raise AppError(code="SPOTIFY_TOKEN_NOT_FOUND", message="Spotify token not found for current user", status_code=401)

        if token.expires_at > datetime.utcnow():
            return token.access_token

        refreshed = spotify_client.refresh_token(refresh_token=token.refresh_token)
        persisted = repo.upsert(
            SpotifyTokenRecord(
                user_id=user_id,
                access_token=refreshed.access_token,
                refresh_token=refreshed.refresh_token,
                expires_at=refreshed.expires_at,
                scope=refreshed.scope,
            )
        )
        return persisted.access_token
