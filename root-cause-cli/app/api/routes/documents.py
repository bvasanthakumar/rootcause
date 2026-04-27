from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.api.schemas import AskRequest, AskResponse, DocumentResponse
from app.api.state import AppState
from app.services.document_service import build_document_result
from app.services.qa_service import answer_followup

router = APIRouter(prefix="/document", tags=["Documents"])


def _get_state(app_state: Any) -> AppState:
    st = getattr(app_state, "rc", None)
    if st is None:
        raise HTTPException(status_code=500, detail="Application not initialized")
    return st


@router.get("/{document_number}", response_model=DocumentResponse)
def get_document(document_number: str, request: Request) -> DocumentResponse:
    st = _get_state(request.app.state)
    match = next((r for r in st.records if r.document_number == document_number), None)
    if not match:
        raise HTTPException(status_code=404, detail="Document Number not found")

    result = build_document_result(match, st.records, st.vendor_stats)
    return DocumentResponse(document=result.document, prediction=result.prediction)


@router.post("/{document_number}/ask", response_model=AskResponse)
def ask_document(document_number: str, req: AskRequest, request: Request) -> AskResponse:
    st = _get_state(request.app.state)
    match = next((r for r in st.records if r.document_number == document_number), None)
    if not match:
        raise HTTPException(status_code=404, detail="Document Number not found")

    result = build_document_result(match, st.records, st.vendor_stats)
    context: dict[str, Any] = {
        "document": result.document,
        "prediction": result.prediction,
    }

    if st.standby_hours_by_doc is not None:
        context["standby"] = {
            "actual_standby_hours": st.standby_hours_by_doc.get(match.document_number)
        }

    if st.llm is None:
        raise HTTPException(status_code=400, detail="LLM is disabled")

    answer = answer_followup(req.question, context, st.llm)
    return AskResponse(answer=answer)
