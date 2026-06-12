from __future__ import annotations

import os

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.modules.auth import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login() -> dict[str, str]:
    authorize_url, state = auth_service.build_authorize_url()
    return {"authorizeUrl": authorize_url, "state": state}


@router.get("/callback")
def callback(state: str, code: str | None = None, scope: str | None = None, db: Session = Depends(get_db)) -> RedirectResponse:
    result = auth_service.handle_callback(state=state, code=code, scope=scope, db=db)

    redirect_to = os.getenv("FRONTEND_REDIRECT_URL", "http://127.0.0.1:5173")
    cookie_name = os.getenv("SESSION_COOKIE_NAME", "agentmusic_session")
    cookie_secure = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"

    response = RedirectResponse(url=redirect_to, status_code=302)
    response.set_cookie(
        key=cookie_name,
        value=result.session_id,
        httponly=True,
        samesite="lax",
        secure=cookie_secure,
        path="/",
    )
    return response
