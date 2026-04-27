from __future__ import annotations

from datetime import date
from typing import Optional, Any

from pydantic import BaseModel, Field


class Record(BaseModel):
    document_number: str = Field(alias="Document Number")
    material_doc_year: Optional[int] = Field(default=None, alias="Material Doc. Year")
    eticket: Optional[str] = Field(default=None, alias="eTicket")
    request_status: str = Field(alias="Request Status")
    short_description: Optional[str] = Field(default=None, alias="Short Description")
    service_type_code: Optional[str] = Field(default=None, alias="Service type code")
    service_text: Optional[str] = Field(default=None, alias="Service Text")
    request_type: Optional[str] = Field(default=None, alias="Request Type")

    required_date: Optional[date] = Field(default=None, alias="Required Date")
    est_end_date: Optional[date] = Field(default=None, alias="EST End Date")
    est_start_date: Optional[date] = Field(default=None, alias="EST Start Date")
    date_to: Optional[date] = Field(default=None, alias="Date To")
    from_date: Optional[date] = Field(default=None, alias="From Date")

    supplier: Optional[str] = Field(default=None, alias="Supplier")
    rig_code: Optional[str] = Field(default=None, alias="Rig Code")
    vendor_name: Optional[str] = Field(default=None, alias="Vendor Name")
    description: Optional[str] = Field(default=None, alias="Description")
    eticket_price_sar: Optional[float] = Field(default=None, alias="eTicket Price(SAR)")

    model_config = {
        "populate_by_name": True,
        "extra": "ignore",
    }


class Prediction(BaseModel):
    estimated_start_date: Optional[date] = None
    estimated_end_date: Optional[date] = None
    predicted_cost_sar: Optional[float] = None
    recommended_vendor: Optional[str] = None
    recommended_vendor_standby_score: Optional[int] = None
    recommended_vendor_mean_standby_hours: Optional[float] = None
    alternative_vendors: list[dict[str, Any]] = []
    rationale: dict[str, Any] = {}

    model_config = {
        "fields": {
            "recommended_vendor_mean_standby_hours": {"exclude": True},
            # Also hide the internal mean value for alternatives; keep standby_score visible.
            "alternative_vendors": {"exclude": {"__all__": {"mean_standby_hours"}}},
        }
    }
