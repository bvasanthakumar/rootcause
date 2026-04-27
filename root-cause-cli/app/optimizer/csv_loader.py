from __future__ import annotations

import csv
from datetime import datetime, date
from typing import Optional

from app.optimizer.models import Record


_DATE_FORMATS = ["%d-%m-%Y", "%Y-%m-%d"]


def _parse_date(raw: str) -> Optional[date]:
    raw = (raw or "").strip()
    if not raw:
        return None

    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def load_records(csv_path: str) -> list[Record]:
    with open(csv_path, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        records: list[Record] = []
        for row in reader:
            # Normalize header keys (trim)
            normalized = { (k or "").strip(): (v or "").strip() for k, v in row.items() }

            # Fix known corruption: "SubmittedWTDS" pattern in Short Description when Service type code is empty
            sd = normalized.get("Short Description", "")
            stc = normalized.get("Service type code", "")
            if sd and not stc and sd.lower().startswith("submitted") and len(sd) > len("Submitted"):
                normalized["Short Description"] = "Submitted"
                normalized["Service type code"] = sd[len("Submitted"):].strip()

            # Parse dates explicitly (pydantic will also try but we want consistent parsing)
            for key in ["Required Date", "EST End Date", "EST Start Date", "Date To", "From Date"]:
                normalized[key] = _parse_date(normalized.get(key, ""))

            # Price
            price_raw = normalized.get("eTicket Price(SAR)", "")
            try:
                normalized["eTicket Price(SAR)"] = float(price_raw) if price_raw else None
            except ValueError:
                normalized["eTicket Price(SAR)"] = None

            rec = Record.model_validate(normalized)
            records.append(rec)

    return records
