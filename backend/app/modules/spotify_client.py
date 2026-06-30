from __future__ import annotations

import base64
import json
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
            json_body: dict[str, Any] | None = {}
            uris = params.get("uris")
            if isinstance(uris, list):
                sanitized_uris = [str(item) for item in uris if isinstance(item, str) and item.strip()]
                if sanitized_uris:
                    json_body["uris"] = sanitized_uris[:100]
            context_uri = params.get("contextUri")
            if isinstance(context_uri, str) and context_uri.strip():
                json_body["context_uri"] = context_uri
            offset_uri = params.get("offsetUri")
            if isinstance(offset_uri, str) and offset_uri.strip():
                json_body["offset"] = {"uri": offset_uri}
            if params.get("positionMs") is not None:
                json_body["position_ms"] = int(params["positionMs"])
            if not json_body:
                json_body = None
        elif action == "pause":
            method, path, query = "PUT", "/me/player/pause", None
            json_body = None
        elif action == "next":
            method, path, query = "POST", "/me/player/next", None
            json_body = None
        elif action == "previous":
            method, path, query = "POST", "/me/player/previous", None
            json_body = None
        elif action == "seek_position":
            method, path, query = "PUT", "/me/player/seek", {"position_ms": int(params["positionMs"])}
            json_body = None
        elif action == "set_volume":
            method, path, query = "PUT", "/me/player/volume", {"volume_percent": int(params["volumePercent"])}
            json_body = None
        elif action == "set_repeat_mode":
            method, path, query = "PUT", "/me/player/repeat", {"state": str(params["repeatMode"])}
            json_body = None
        elif action == "set_shuffle":
            method, path, query = "PUT", "/me/player/shuffle", {"state": bool(params["shuffle"])}
            json_body = None
        else:
            raise AppError(code="UNSUPPORTED_PLAYBACK_ACTION", message=f"Unsupported action: {action}", status_code=400)

        self._request_api(
            method,
            path,
            access_token=access_token,
            query=query,
            json_body=json_body,
            allow_no_content=True,
        )

    def get_queue(self, access_token: str) -> dict[str, Any]:
        payload = self._request_api("GET", "/me/player/queue", access_token=access_token)
        return {
            "currently_playing": payload.get("currently_playing"),
            "queue": payload.get("queue", []),
        }

    def add_queue_item(self, access_token: str, uri: str) -> None:
        self._request_api("POST", "/me/player/queue", access_token=access_token, query={"uri": uri}, allow_no_content=True)

    def get_current_user_playlists(self, access_token: str, *, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        query = {
            "limit": max(1, min(limit, 50)),
            "offset": max(0, offset),
        }
        return self._request_api("GET", "/me/playlists", access_token=access_token, query=query)

    def get_playlist_items(
        self,
        access_token: str,
        playlist_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
        market: str | None = None,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {
            "limit": max(1, min(limit, 100)),
            "offset": max(0, offset),
        }
        if market:
            query["market"] = market
        return self._request_api("GET", f"/playlists/{playlist_id}/items", access_token=access_token, query=query)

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
            query={"q": q, "type": "track", "limit": max(1, min(limit, 10))},
        )

    def create_playlist(self, access_token: str, name: str, description: str = "", public: bool = False) -> dict[str, Any]:
        user = self.get_current_user_profile(access_token)
        user_id = user.get("id")
        if not isinstance(user_id, str):
            raise AppError(code="SPOTIFY_USER_ID_MISSING", message="Could not determine Spotify user ID", status_code=502)
        return self._request_api(
            "POST",
            f"/users/{user_id}/playlists",
            access_token=access_token,
            json_body={
                "name": name,
                "description": description,
                "public": public,
            },
        )

    def add_tracks_to_playlist(self, access_token: str, playlist_id: str, uris: list[str]) -> dict[str, Any]:
        sanitized = [str(u) for u in uris if isinstance(u, str) and u.strip() and u.startswith("spotify:track:")]
        if not sanitized:
            raise AppError(code="NO_VALID_TRACK_URIS", message="No valid Spotify track URIs provided", status_code=400)
        chunks = [sanitized[i:i + 100] for i in range(0, len(sanitized), 100)]
        results = []
        for chunk in chunks:
            result = self._request_api(
                "POST",
                f"/playlists/{playlist_id}/tracks",
                access_token=access_token,
                json_body={"uris": chunk},
            )
            results.append(result)
        return {"snapshot_ids": results}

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
            spotify_error = detail.get("error") if isinstance(detail.get("error"), dict) else {}
            spotify_message = spotify_error.get("message") if isinstance(spotify_error.get("message"), str) else None
            spotify_reason = spotify_error.get("reason") if isinstance(spotify_error.get("reason"), str) else None
            detail_text = response.text
            if detail:
                try:
                    detail_text = json.dumps(detail, ensure_ascii=False)
                except Exception:
                    detail_text = response.text
            if spotify_reason == "NO_ACTIVE_DEVICE":
                raise AppError(
                    code="SPOTIFY_NO_ACTIVE_DEVICE",
                    message="No active Spotify device found. Open Spotify on one of your devices and start playback, then try again.",
                    status_code=409,
                )
            raise AppError(
                code="SPOTIFY_API_ERROR",
                message=(
                    f"Spotify API failed ({response.status_code}) [{method} {path}] "
                    f"query={query or {}} body={json_body or {}}: "
                    f"{spotify_message or response.text}. detail={detail_text}"
                ),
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


def require_token_scopes(user_id: str, required_scopes: list[str]) -> None:
    database_url = os.getenv("DATABASE_URL", "sqlite:///./agentmusic.db")
    session_factory = create_session_factory(database_url)
    with session_factory() as db:
        repo = SQLiteSpotifyTokenRepository(db)
        token = repo.get_by_user_id(user_id)
        if token is None:
            raise AppError(code="SPOTIFY_TOKEN_NOT_FOUND", message="Spotify token not found for current user", status_code=401)

        granted = set(scope for scope in (token.scope or "").split(" ") if scope)
        missing = [scope for scope in required_scopes if scope and scope not in granted]
        if missing:
            raise AppError(
                code="SPOTIFY_SCOPE_MISSING",
                message=f"Required Spotify scopes missing: {', '.join(missing)}. Reconnect Spotify to grant the updated permissions.",
                status_code=403,
            )
