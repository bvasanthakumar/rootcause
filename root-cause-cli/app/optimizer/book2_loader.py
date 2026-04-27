from __future__ import annotations

import csv
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Book2StandbyRow:
    document_number: str
    duration_hours: Optional[float]
    is_standby: bool


def load_book2_standby_rows(csv_path: str) -> list[Book2StandbyRow]:
    with open(csv_path, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows: list[Book2StandbyRow] = []
        for r in reader:
            doc = (r.get("Document Number") or "").strip()
            if not doc:
                continue

            dur_raw = (r.get("duration_hours") or "").strip()
            dur: Optional[float]
            try:
                dur = float(dur_raw) if dur_raw else None
            except ValueError:
                dur = None

            standby_raw = (r.get("is_standby") or "").strip().lower()
            is_standby = standby_raw in {"true", "1", "yes", "y"}

            rows.append(
                Book2StandbyRow(
                    document_number=doc,
                    duration_hours=dur,
                    is_standby=is_standby,
                )
            )

    return rows


def compute_standby_hours_by_document(rows: list[Book2StandbyRow]) -> dict[str, float]:
    out: dict[str, float] = {}
    for r in rows:
        if not r.is_standby:
            continue
        if r.duration_hours is None:
            continue
        out[r.document_number] = out.get(r.document_number, 0.0) + float(r.duration_hours)
    return out
