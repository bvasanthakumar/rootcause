from __future__ import annotations

from typing import Any

from langchain_core.language_models import LLM

from app.prompts.qa_prompts import build_followup_prompt


def _maybe_answer_standby(question: str, context: dict[str, Any]) -> str | None:
    q = (question or "").lower()
    if "standby" not in q and "sby" not in q:
        return None

    doc = context.get("document") or {}
    pred = context.get("prediction") or {}
    standby_ctx = context.get("standby") or {}

    status = str(doc.get("Request Status") or "").strip().lower()
    actual = standby_ctx.get("actual_standby_hours")

    # Paid: answer with actual standby hours if present.
    if status == "invp":
        if actual is None:
            return "Standby hours are not available for this paid document (Book2 not linked)."
        try:
            return f"Actual standby: {float(actual):.2f} hours."
        except (TypeError, ValueError):
            return f"Actual standby: {actual} hours."

    # SUBT/ACPT: answer with vendor standby rating (computed from paid history for same service+vendor)
    score = pred.get("recommended_vendor_standby_score")
    vendor = pred.get("recommended_vendor")

    if "rating" in q or "score" in q:
        if vendor and score is not None:
            return f"{vendor} standby rating: {score}/5 (higher = less standby)."
        return "Standby rating is not available for this service/vendor (no paid-history standby data)."

    if "average" in q or "avg" in q:
        if vendor and score is not None:
            return f"Avg standby (based on paid history) for {vendor}: rating {score}/5."
        return "Average standby is not available for this service/vendor (no paid-history standby data)."

    # If user asks generally about standby for this document, default to the rating.
    if vendor and score is not None:
        return f"Standby rating for recommended vendor {vendor}: {score}/5."
    return None


def _augment_context_with_standby_facts(context: dict[str, Any]) -> dict[str, Any]:
    doc = context.get("document") or {}
    pred = context.get("prediction") or {}
    standby_ctx = context.get("standby") or {}

    status = str(doc.get("Request Status") or "").strip().lower()
    vendor = pred.get("recommended_vendor")
    score = pred.get("recommended_vendor_standby_score")
    actual = standby_ctx.get("actual_standby_hours")

    alternatives = pred.get("alternative_vendors") or []
    vendors_for_compare: list[dict[str, Any]] = []
    if vendor:
        vendors_for_compare.append(
            {
                "vendor_name": vendor,
                "standby_score": score,
            }
        )
    if isinstance(alternatives, list):
        for a in alternatives:
            if isinstance(a, dict) and a.get("vendor_name"):
                vendors_for_compare.append(
                    {
                        "vendor_name": a.get("vendor_name"),
                        "standby_score": a.get("standby_score"),
                    }
                )

    # Best vendor for standby is the one with the MAX standby_score.
    comparable = [v for v in vendors_for_compare if isinstance(v.get("standby_score"), (int, float))]
    best_vendor = None
    if comparable:
        best_vendor = max(comparable, key=lambda x: float(x["standby_score"]))["vendor_name"]

    facts: dict[str, Any] = {
        "request_status": status,
        "recommended_vendor": vendor,
        "recommended_vendor_standby_score": score,
        "actual_standby_hours": actual,
        "vendors": vendors_for_compare,
        "best_vendor_by_score": best_vendor,
        "rules": {
            "higher_score_is_better": True,
            "meaning": "Higher standby_score means LESS standby time (less wasted time).",
            "selection": "When asked who has least standby, choose the vendor with the HIGHEST standby_score.",
        },
    }

    # Keep original keys intact; just add a helper block for the LLM.
    out = dict(context)
    out["standby_facts"] = facts
    out["assistant_note"] = (
        "For standby questions, ONLY use standby_facts.* values. "
        "Key rule: HIGHER standby_score means LESS standby (better). "
        "When asked 'least standby', pick the HIGHEST standby_score. "
        "Do not invent missing numbers. If a value is null/missing, say it is not available."
    )
    return out


def answer_followup(question: str, context: dict[str, Any], llm: LLM | None) -> str:
    if llm is None:
        standby = _maybe_answer_standby(question, context)
        if standby:
            return standby
        return "LLM is disabled. Ask about vendor alternatives or re-run with LLM_PROVIDER enabled."

    # If this is a standby-related question, still use the LLM, but give it a strict factual block.
    q = (question or "").lower()
    augmented_context = _augment_context_with_standby_facts(context) if ("standby" in q or "sby" in q) else context

    prompt = build_followup_prompt(augmented_context, question)
    raw = llm.invoke(prompt)
    text = str(raw).strip()

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) > 2:
        return "\n".join(lines[:2])

    return text
