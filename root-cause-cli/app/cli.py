from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any

from langchain_core.language_models import LLM

from app.core.config import settings
from app.llm.provider import get_llm
from app.optimizer.book2_loader import compute_standby_hours_by_document, load_book2_standby_rows
from app.optimizer.csv_loader import load_records
from app.optimizer.optimizer import build_prediction, compute_vendor_stats
from app.services.document_service import build_document_result
from app.services.qa_service import answer_followup


def _public_provider_name() -> str:
    provider = (settings.llm_provider or "none").lower().strip()
    if provider == "gemini" and settings.hide_gemini:
        return "metabrain"
    return provider


def _try_parse_date_from_text(text: str):
    match = re.search(r"\b(\d{2}-\d{2}-\d{4})\b", text)
    if not match:
        return None
    raw = match.group(1)
    try:
        return datetime.strptime(raw, "%d-%m-%Y").date()
    except ValueError:
        return None


def _answer_date_what_if(
    question: str,
    context: dict[str, Any],
    convo_state: dict[str, Any],
) -> str | None:
    q = question.lower()

    wants_start = "start" in q
    wants_end = "end" in q
    mentions_estimated = "estimate" in q or "estimated" in q
    is_date_related = "date" in q or wants_start or wants_end or mentions_estimated
    if not is_date_related:
        return None

    new_date = _try_parse_date_from_text(question)
    if new_date is None:
        # If user previously provided a date and now says e.g. "estimated start date",
        # reuse the last date.
        new_date = convo_state.get("last_date_what_if")
    else:
        convo_state["last_date_what_if"] = new_date

    if new_date is None:
        return (
            "Tell me the new date in DD-MM-YYYY. Example: 'estimated start date to 26-05-2025'."
        )

    pred = context.get("prediction") or {}
    start_raw = pred.get("estimated_start_date")
    end_raw = pred.get("estimated_end_date")
    if not start_raw or not end_raw:
        return None

    try:
        start = datetime.strptime(str(start_raw), "%Y-%m-%d").date()
        end = datetime.strptime(str(end_raw), "%Y-%m-%d").date()
    except ValueError:
        return None

    duration_days = (end - start).days
    delta_days = (new_date - start).days
    new_end = end + timedelta(days=delta_days)

    if wants_start and wants_end:
        return (
            f"If you move the start date to {new_date.isoformat()}, "
            f"the end date will move by the same {delta_days} day(s) to {new_end.isoformat()} "
            f"(duration stays {duration_days} day(s))."
        )

    if wants_start:
        return (
            f"If you move the start date to {new_date.isoformat()}, "
            f"the end date will move by the same {delta_days} day(s) to {new_end.isoformat()} "
            f"(duration stays {duration_days} day(s))."
        )

    if wants_end:
        # If user moves end date only, we can compute new duration.
        new_duration = (new_date - start).days
        return (
            f"If you move the end date to {new_date.isoformat()}, "
            f"the duration becomes {new_duration} day(s) (start stays {start.isoformat()})."
        )

    return (
        "Do you mean the estimated start date or estimated end date? "
        "You can say 'estimated start date' or 'estimated end date'."
    )


def _answer_followup(
    question: str,
    context: dict[str, Any],
    llm: LLM | None,
    convo_state: dict[str, Any],
) -> str:
    if settings.rule_based_whatif_enabled:
        date_what_if = _answer_date_what_if(question, context, convo_state)
        if date_what_if:
            return date_what_if

    return answer_followup(question, context, llm)


def run_cli() -> None:
    records = load_records(settings.dataset_csv_path)

    standby_hours_by_doc = None
    if settings.book2_csv_path:
        b2_path = settings.book2_csv_path
        try:
            rows = load_book2_standby_rows(b2_path)
            standby_hours_by_doc = compute_standby_hours_by_document(rows)
        except FileNotFoundError:
            standby_hours_by_doc = None

    vendor_stats = compute_vendor_stats(records, standby_hours_by_doc=standby_hours_by_doc)
    llm = get_llm()

    if settings.debug_llm:
        print(f"[debug] llm_provider={settings.llm_provider} hide_gemini={settings.hide_gemini} rule_based_whatif_enabled={settings.rule_based_whatif_enabled}")

    print(f"{_public_provider_name()}: Enter Document Number")

    while True:
        doc = input("> ").strip()
        if not doc:
            continue
        if doc.lower() in {"exit", "quit"}:
            return

        match = next((r for r in records if r.document_number == doc), None)
        if not match:
            print(json.dumps({"error": "Document Number not found", "document_number": doc}, indent=2))
            continue

        result = build_document_result(match, records, vendor_stats)
        output = {
            "document": result.document,
            "prediction": result.prediction,
        }

        # Enrich context for standby QA.
        # - For paid documents: include actual standby hours observed in Book2.
        # - For SUBT/ACPT: prediction already includes vendor standby rating.
        if standby_hours_by_doc is not None:
            output["standby"] = {
                "actual_standby_hours": standby_hours_by_doc.get(match.document_number)
            }
        print(json.dumps(output, default=str, indent=2))

        # Follow-up loop for this document
        convo_state: dict[str, Any] = {
            "last_date_what_if": None,
        }
        while True:
            q = input("User: ").strip()
            if not q:
                continue
            if q.lower() in {"back", "b"}:
                print(f"{_public_provider_name()}: Enter Document Number")
                break
            if q.lower() in {"exit", "quit"}:
                return

            ctx = output
            ans = _answer_followup(q, ctx, llm, convo_state)
            print(f"{_public_provider_name()}: {ans}")
