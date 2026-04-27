from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from langchain_core.language_models import LLM

from app.optimizer.models import Record
from app.optimizer.optimizer import VendorStats


@dataclass
class AppState:
    records: list[Record]
    vendor_stats: list[VendorStats]
    llm: LLM | None
    standby_hours_by_doc: Optional[dict[str, float]] = None
