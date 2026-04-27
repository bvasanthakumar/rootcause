from __future__ import annotations

import os

from fastapi import FastAPI

from app.api.routes import documents, health
from app.api.state import AppState
from app.core.config import settings
from app.llm.provider import get_llm
from app.optimizer.book2_loader import compute_standby_hours_by_document, load_book2_standby_rows
from app.optimizer.csv_loader import load_records
from app.optimizer.optimizer import compute_vendor_stats


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)

    app.include_router(health.router)
    app.include_router(documents.router)

    @app.on_event("startup")
    def _startup() -> None:
        csv_path = settings.dataset_csv_path
        if not os.path.isabs(csv_path):
            csv_path = os.path.abspath(csv_path)

        if not os.path.exists(csv_path):
            raise RuntimeError(
                "Dataset CSV not found. Set DATASET_CSV_PATH in .env to a valid path. "
                f"Got: {settings.dataset_csv_path} | Resolved: {csv_path}"
            )

        records = load_records(csv_path)

        standby_hours_by_doc = None
        if settings.book2_csv_path:
            b2_path = settings.book2_csv_path
            if not os.path.isabs(b2_path):
                b2_path = os.path.abspath(b2_path)
            if os.path.exists(b2_path):
                rows = load_book2_standby_rows(b2_path)
                standby_hours_by_doc = compute_standby_hours_by_document(rows)

        vendor_stats = compute_vendor_stats(records, standby_hours_by_doc=standby_hours_by_doc)
        llm = get_llm()
        app.state.rc = AppState(
            records=records,
            vendor_stats=vendor_stats,
            llm=llm,
            standby_hours_by_doc=standby_hours_by_doc,
        )

    return app


app = create_app()
