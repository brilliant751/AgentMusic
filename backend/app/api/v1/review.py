from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.v1._session import require_session
from app.db.dependencies import get_db
from app.modules.review_service import review_service

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/daily")
def get_daily(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = require_session(request)
    return review_service.get_daily(db, session.user_id)


@router.get("/weekly")
def get_weekly(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = require_session(request)
    return review_service.get_weekly(db, session.user_id)
