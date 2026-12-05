from contextlib import asynccontextmanager
import os
import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine, SessionLocal
from .models.entities import (
    Bond, Transaction, Issuer, CreditRating, DatasetRecord,
    ModelRegistry, CalibrationRun, PreprocessingRun,
)
from .api.routes import router
from .services import state


@asynccontextmanager
async def lifespan(app):
    startup()
    yield


app = FastAPI(
    title="Yubi Illiquid Asset Valuation Engine",
    version="1.1.0",
    description=(
        "Historical fixed-income valuation with DCF, comparable screening, "
        "machine-learning estimates and split-conformal prediction intervals."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        x.strip() for x in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://localhost:8080"
        ).split(",") if x.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


def _iso_date(value, fallback):
    if value is None or pd.isna(value):
        value = fallback
    return pd.to_datetime(value).date().isoformat()


def startup():
    Base.metadata.create_all(bind=engine)
    frame = state.bootstrap()
    db = SessionLocal()
    try:
        if db.query(Bond).count() == 0:
            for row in frame.drop_duplicates("bond_id", keep="last").to_dict("records"):
                maturity = _iso_date(row.get("maturity_date"), row["as_of_date"])
                issue = _iso_date(row.get("issue_date"), row["as_of_date"])
                db.add(Bond(
                    id=str(row["bond_id"]),
                    issuer=str(row.get("issuer", "Unknown issuer")),
                    sector=str(row.get("sector", "UNKNOWN")),
                    face_value=float(row["face_value"]),
                    coupon_rate=float(row["coupon_rate"]),
                    issue_date=issue,
                    maturity_date=maturity,
                    frequency=int(row.get("frequency", 2)),
                    rating=str(row.get("rating", "UNKNOWN")),
                    currency=str(row.get("currency", "INR")),
                    seniority=str(row.get("seniority", "UNKNOWN")),
                    source_type=str(row.get("source_type", "UNKNOWN")),
                ))
            for row in frame.to_dict("records"):
                volume = row.get("volume", 0)
                volume = 0 if volume is None or pd.isna(volume) else float(volume)
                db.add(Transaction(
                    bond_id=str(row["bond_id"]),
                    trade_date=_iso_date(row.get("as_of_date"), row["maturity_date"]),
                    price=float(row["price"]),
                    volume=volume,
                    source_type=str(row.get("source_type", "UNKNOWN")),
                ))
            for name, sector in frame[["issuer", "sector"]].drop_duplicates().itertuples(
                index=False, name=None
            ):
                db.merge(Issuer(name=str(name), sector=str(sector)))
            db.commit()

        if db.query(DatasetRecord).count() == 0:
            source_types = sorted(frame["source_type"].astype(str).unique().tolist())
            db.add(DatasetRecord(
                name="Active dataset restored at startup",
                provider="Local project data",
                source_type=source_types[0] if len(source_types) == 1 else "mixed",
                file_format="CSV",
                record_count=len(frame),
                access_status="loaded",
                limitations=(
                    "Source provenance is preserved per observation. "
                    "Synthetic records are not actual market trades."
                ),
            ))
            db.add(PreprocessingRun(
                dataset_id=None, quality_report=state.quality
            ))

        if state.model.pipeline is not None and db.query(ModelRegistry).count() == 0:
            version = state.model_version or "initial-v1"
            db.add(ModelRegistry(
                model_name=state.model.model_name,
                version=version,
                metrics=state.model.metrics,
                active=True,
            ))
            db.add(CalibrationRun(
                model_version=version,
                method="Normalized split conformal absolute residual",
                calibration_count=state.model.calibrator.n,
                metrics=state.model.metrics.get("test_coverage", {}),
            ))
        active = (
            db.query(ModelRegistry)
            .filter(ModelRegistry.active == True)
            .order_by(ModelRegistry.id.desc())
            .first()
        )
        if active:
            state.model_version = active.version
        db.commit()
    finally:
        db.close()


@app.get("/")
def root():
    return {
        "application": "Yubi Illiquid Asset Valuation Engine",
        "docs": "/docs",
        "health": "/api/health",
        "frontend": "React/Vite",
    }
