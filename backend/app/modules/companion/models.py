from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class CompanionAction(BaseModel):
    type: str
    label: str
    payload: dict[str, Any]


class CompanionReply(BaseModel):
    empathy: str
    reason: str
    actions: list[CompanionAction]
