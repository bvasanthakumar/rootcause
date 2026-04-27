from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel


class DocumentResponse(BaseModel):
    document: dict[str, Any]
    prediction: Optional[dict[str, Any]] = None


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
