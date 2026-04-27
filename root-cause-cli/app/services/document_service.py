from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.optimizer.models import Record
from app.optimizer.optimizer import VendorStats, build_prediction


@dataclass
class DocumentResult:
    document: dict
    prediction: dict | None


def build_document_result(
    record: Record,
    records: list[Record],
    vendor_stats: list[VendorStats],
) -> DocumentResult:
    prediction = build_prediction(record, records, vendor_stats)
    prediction_payload = None
    if prediction:
        prediction_payload = prediction.model_dump()
        if not settings.show_rationale:
            prediction_payload.pop("rationale", None)

    return DocumentResult(
        document=record.model_dump(by_alias=True),
        prediction=prediction_payload,
    )
