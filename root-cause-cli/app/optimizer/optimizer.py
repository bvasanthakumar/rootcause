from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median
from typing import Optional

from app.core.config import settings
from app.optimizer.models import Record, Prediction


STATUSES_NEED_PREDICTION = {"subt", "acpt"}


def _days_between(start: date, end: date) -> int:
    return max(0, (end - start).days)


@dataclass(frozen=True)
class VendorStats:
    vendor_name: str
    service_type_code: str
    n: int
    median_duration_days: Optional[float]
    median_cost_sar: Optional[float]
    mean_standby_hours: Optional[float] = None


def compute_vendor_stats(
    records: list[Record],
    standby_hours_by_doc: Optional[dict[str, float]] = None,
) -> list[VendorStats]:
    paid = [r for r in records if (r.request_status or "").lower() == "invp"]

    buckets: dict[tuple[str, str], dict[str, list[float]]] = {}
    for r in paid:
        if not r.vendor_name or not r.service_type_code:
            continue
        if r.eticket_price_sar is None:
            continue

        key = (r.service_type_code, r.vendor_name)
        b = buckets.setdefault(key, {"dur": [], "cost": [], "standby": []})
        if r.from_date and r.date_to:
            b["dur"].append(float(_days_between(r.from_date, r.date_to)))
        b["cost"].append(float(r.eticket_price_sar))
        if standby_hours_by_doc is not None:
            sb = standby_hours_by_doc.get(r.document_number)
            if sb is not None:
                b["standby"].append(float(sb))

    stats: list[VendorStats] = []
    for (service_type_code, vendor_name), vals in buckets.items():
        stats.append(
            VendorStats(
                vendor_name=vendor_name,
                service_type_code=service_type_code,
                n=min(len(vals["dur"]), len(vals["cost"])),
                median_duration_days=median(vals["dur"]) if vals["dur"] else None,
                median_cost_sar=median(vals["cost"]) if vals["cost"] else None,
                mean_standby_hours=(sum(vals["standby"]) / len(vals["standby"])) if vals["standby"] else None,
            )
        )
    return stats


def _standby_score_1_to_5(standby_norm: float) -> int:
    # standby_norm: 0 = least standby, 1 = most standby
    # score: 5 = best (least standby), 1 = worst (most standby)
    s = int(round(5 - 4 * standby_norm))
    return max(1, min(5, s))


def mean_cost_by_service_type(records: list[Record], service_type_code: str) -> Optional[float]:
    paid = [r for r in records if (r.request_status or "").lower() == "invp"]
    costs: list[float] = []
    for r in paid:
        if (r.service_type_code or "").strip() != service_type_code:
            continue
        if r.eticket_price_sar is None:
            continue
        costs.append(float(r.eticket_price_sar))

    return (sum(costs) / len(costs)) if costs else None


def _normalize(values: list[float]) -> dict[float, float]:
    if not values:
        return {}
    vmin = min(values)
    vmax = max(values)
    if vmax == vmin:
        return {v: 0.0 for v in values}
    return {v: (v - vmin) / (vmax - vmin) for v in values}


def recommend_vendors(
    vendor_stats: list[VendorStats],
    service_type_code: str,
    weight_duration: float = 0.5,
    weight_cost: float = 0.5,
    weight_standby: float = 0.0,
) -> list[dict]:
    rows = [vs for vs in vendor_stats if vs.service_type_code == service_type_code]
    if not rows:
        return []

    durations = [vs.median_duration_days for vs in rows if vs.median_duration_days is not None]
    costs = [vs.median_cost_sar for vs in rows if vs.median_cost_sar is not None]
    standby = [vs.mean_standby_hours for vs in rows if vs.mean_standby_hours is not None]
    dur_norm = _normalize([float(x) for x in durations])
    cost_norm = _normalize([float(x) for x in costs])
    standby_norm = _normalize([float(x) for x in standby])

    recs: list[dict] = []
    for vs in rows:
        d = float(vs.median_duration_days or 0.0)
        c = float(vs.median_cost_sar or 0.0)
        sb = float(vs.mean_standby_hours or 0.0)
        sbn = standby_norm.get(sb, 1.0) if standby_norm else 1.0

        # Lower is better for duration/cost/standby (normalized). Convert standby into a 1-5 rating for display.
        standby_score = _standby_score_1_to_5(sbn) if standby_norm else None

        score = (
            weight_duration * dur_norm.get(d, 1.0)
            + weight_cost * cost_norm.get(c, 1.0)
            + weight_standby * sbn
        )
        recs.append(
            {
                "vendor_name": vs.vendor_name,
                "score": score,
                "median_duration_days": vs.median_duration_days,
                "median_cost_sar": vs.median_cost_sar,
                "mean_standby_hours": vs.mean_standby_hours,
                "standby_score": standby_score,
                "n": vs.n,
            }
        )

    recs.sort(key=lambda r: (r["score"], r["median_cost_sar"] or 1e18, r["median_duration_days"] or 1e18))
    return recs


def estimate_dates(
    record: Record,
    typical_duration_days: Optional[float],
) -> tuple[Optional[date], Optional[date]]:
    if not record.required_date:
        return (None, None)

    dur = int(round(typical_duration_days)) if typical_duration_days is not None else 7
    # Preventive planning rule: the service should END on/before the required date.
    # So we anchor end to required_date and back-calculate the start using typical duration.
    end = record.required_date
    start = end - timedelta(days=dur)
    return (start, end)


def build_prediction(
    record: Record,
    records: list[Record],
    vendor_stats: list[VendorStats],
) -> Prediction | None:
    status = (record.request_status or "").lower().strip()
    if status not in STATUSES_NEED_PREDICTION:
        return None

    if not record.service_type_code:
        return Prediction(rationale={"reason": "missing service_type_code"})

    if settings.debug_llm:
        any_sb = any(vs.mean_standby_hours is not None for vs in vendor_stats)
        print(
            "[debug][standby] build_prediction "
            f"doc={record.document_number} status={(record.request_status or '').strip()} "
            f"service={record.service_type_code} vendor_on_record={(record.vendor_name or '').strip()} "
            f"any_vendorstats_standby_loaded={any_sb}"
        )

    # Standby is incorporated in ranking when Book2 cleaned data is available at startup.
    # Higher standby_score means LESS standby time (better).
    weight_duration = 0.5
    weight_cost = 0.5
    weight_standby = float(getattr(settings, "weight_standby", 0.0) or 0.0)

    recs = recommend_vendors(
        vendor_stats,
        record.service_type_code,
        weight_duration=weight_duration,
        weight_cost=weight_cost,
        weight_standby=weight_standby,
    )

    recommended_vendor = recs[0]["vendor_name"] if recs else None
    alternatives = [
        {
            "vendor_name": r.get("vendor_name"),
            "standby_score": r.get("standby_score"),
            "mean_standby_hours": r.get("mean_standby_hours"),
        }
        for r in recs[1:4]
    ]

    recommended_vendor_standby_score: Optional[int] = None
    recommended_vendor_mean_standby_hours: Optional[float] = None
    if recs:
        recommended_vendor_standby_score = recs[0].get("standby_score")
        recommended_vendor_mean_standby_hours = recs[0].get("mean_standby_hours")

    if settings.debug_llm and recs:
        print(
            "[debug][standby] recommended "
            f"vendor={recommended_vendor} standby_score={recommended_vendor_standby_score} "
            f"mean_standby_hours={recommended_vendor_mean_standby_hours} "
            f"ranking_has_standby_fields={'standby_score' in recs[0] or 'mean_standby_hours' in recs[0]}"
        )

    predicted_cost: Optional[float] = mean_cost_by_service_type(records, record.service_type_code)

    typical_duration = recs[0]["median_duration_days"] if recs else None
    est_start, est_end = estimate_dates(record, typical_duration)

    return Prediction(
        estimated_start_date=est_start,
        estimated_end_date=est_end,
        predicted_cost_sar=predicted_cost,
        recommended_vendor=recommended_vendor,
        recommended_vendor_standby_score=recommended_vendor_standby_score,
        recommended_vendor_mean_standby_hours=recommended_vendor_mean_standby_hours,
        alternative_vendors=alternatives,
        rationale={
            "service_type_code": record.service_type_code,
            "ranking": recs[:5],
            "weights": {"duration": weight_duration, "cost": weight_cost, "standby": weight_standby},
        },
    )
