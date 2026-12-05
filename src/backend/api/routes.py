from datetime import date
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import json
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from ..database import get_db, SessionLocal
from ..models.entities import Bond, Transaction, Valuation, DatasetRecord, PreprocessingRun, ModelRegistry, CalibrationRun, EvaluationResult, AuditLog, CreditRating
from ..services import state
from ..services.state import bootstrap, model
from ..data_ingestion.synthetic import generate_synthetic_bonds
from ..preprocessing.pipeline import preprocess
from ..valuation.dcf import dcf_price, bond_price_details, SUPPORTED_DAY_COUNTS
from ..valuation.comparables import find_comparables
from ..data_ingestion.real_observations import build_real_observations
from ..uncertainty.conformal import SplitConformalRegressor

router=APIRouter(prefix="/api")

def _persist_dataset(frame:pd.DataFrame,db:Session,dataset_name="Active dataset",provider="User upload"):
    """Replace the active demo dataset atomically; source_type remains explicit."""
    try:
        db.query(Transaction).delete(synchronize_session=False)
        db.query(Bond).delete(synchronize_session=False)
        for r in frame.drop_duplicates(subset=["bond_id"], keep="last").to_dict("records"):
            maturity = pd.to_datetime(r["maturity_date"]).date().isoformat()
            issue_value = r.get("issue_date")
            issue = (
                pd.to_datetime(issue_value).date().isoformat()
                if issue_value is not None and not pd.isna(issue_value)
                else pd.to_datetime(r["as_of_date"]).date().isoformat()
            )
            db.add(Bond(
                id=str(r["bond_id"]), issuer=str(r.get("issuer", "Unknown issuer")),
                sector=str(r.get("sector", "Other")), face_value=float(r["face_value"]),
                coupon_rate=float(r["coupon_rate"]), issue_date=issue,
                maturity_date=maturity, frequency=int(r.get("frequency", 2)),
                rating=str(r.get("rating", "UNKNOWN")),
                currency=str(r.get("currency", "INR")),
                seniority=str(r.get("seniority", "Unknown")),
                source_type=str(r.get("source_type", "UNKNOWN")),
            ))
        for r in frame.to_dict("records"):
            volume = r.get("volume", 0)
            volume = 0 if volume is None or pd.isna(volume) else float(volume)
            db.add(Transaction(
                bond_id=str(r["bond_id"]),
                trade_date=pd.to_datetime(r["as_of_date"]).date().isoformat(),
                price=float(r["price"]), volume=volume,
                source_type=str(r.get("source_type", "UNKNOWN")),
            ))
        source_types=sorted(frame.get("source_type",pd.Series("unknown",index=frame.index)).astype(str).unique().tolist())
        db.add(DatasetRecord(name=dataset_name,provider=provider,source_type=source_types[0] if len(source_types)==1 else "mixed",file_format="tabular",record_count=len(frame),access_status="loaded",limitations="Preserve and verify source provenance."))
        db.add(PreprocessingRun(dataset_id=None,quality_report={"records":len(frame),"source_types":source_types}))
        db.add(AuditLog(action="dataset_loaded",entity_type="dataset",entity_id=dataset_name,details={"records":len(frame),"source_types":source_types}))
        db.commit()
    except Exception:
        db.rollback()
        raise

class BondInput(BaseModel):
    bond_id:str=Field(min_length=1,max_length=64); issuer:str="User supplied issuer"; sector:str="Other"
    face_value:float=Field(gt=0); coupon_rate:float=Field(ge=0,le=1); maturity_date:date
    frequency:int=2; rating:str="BBB"; currency:str="INR"; seniority:str="Senior Unsecured"
    benchmark_yield:float=Field(default=.065,ge=-.05,le=.5); credit_spread:float=Field(default=.023,ge=0,le=.5)
    as_of_date:date=Field(default_factory=date.today); days_since_last_trade:int=Field(default=90,ge=0)
    day_count_convention:str="ACT/365F"

def _reset_active_model(source_types=None):
    model.pipeline = None
    model.calibrator = SplitConformalRegressor()
    model.model_name = "untrained"
    model.metrics = {}
    model.use_dcf = False
    state.model_version = "untrained"
    normalized = sorted({str(x).upper() for x in (source_types or [])})
    state.active_source_type = normalized[0] if len(normalized) == 1 else None
    state.invalidate_model_artifact()


@router.get("/health")
def health():
    db = SessionLocal()
    database_status = "connected"
    try:
        db.execute(select(1))
    except Exception:
        database_status = "unavailable"
    finally:
        db.close()
    return {
        "status": "ok" if database_status == "connected" else "degraded",
        "database": database_status,
        "model_trained": model.pipeline is not None,
        "version": "1.1.0",
    }
@router.get("/config")
def config():
    return {
        "currency": "INR",
        "supported_frequencies": [1, 2, 4, 12],
        "day_count_conventions": list(SUPPORTED_DAY_COUNTS),
        "interval_levels": [80, 90, 95],
        "illiquid_days_threshold": 90,
        "model": model.model_name,
    }
@router.get("/dashboard/summary")
def summary(db:Session=Depends(get_db)):
    bootstrap()
    ds = state.dataset
    illiquid = 0
    if ds is not None and len(ds) and "is_illiquid" in ds:
        illiquid = int(ds.loc[ds["is_illiquid"] == True, "bond_id"].nunique())
    return {
        "bonds": int(db.scalar(select(func.count()).select_from(Bond)) or 0),
        "transactions": int(db.scalar(select(func.count()).select_from(Transaction)) or 0),
        "valuations": int(db.scalar(select(func.count()).select_from(Valuation)) or 0),
        "illiquid_bonds": illiquid,
        "illiquidity_rule": "At least 90 days since last trade; unknown trade-age is not classified as illiquid.",
        "model": model.model_name,
        "metrics": model.metrics,
        "quality": state.quality,
    }


@router.get("/dashboard/analytics")
def dashboard_analytics():
    bootstrap()
    ds = state.dataset.copy()
    def counts(series):
        return [{"name": str(k), "value": int(v)} for k, v in series.fillna("UNKNOWN").astype(str).value_counts().items()]
    price = pd.to_numeric(ds["price"], errors="coerce").dropna()
    if len(price):
        hist = pd.cut(price, bins=min(10, max(2, price.nunique())), duplicates="drop").value_counts().sort_index()
        price_distribution = [{"name": str(k), "count": int(v)} for k, v in hist.items()]
    else:
        price_distribution = []
    return {
        "price_distribution": price_distribution,
        "rating_distribution": counts(ds.get("rating", pd.Series("UNKNOWN", index=ds.index))),
        "liquidity_distribution": counts(ds.get("liquidity_group", pd.Series("UNKNOWN", index=ds.index))),
        "model_comparison": model.metrics.get("model_comparison", {}),
        "prediction_interval_coverage": model.metrics.get("test_coverage", {}),
        "group_metrics": model.metrics.get("group_metrics", {}),
    }
@router.get("/data/summary")
def data_summary():
    bootstrap()
    root = Path(__file__).resolve().parents[3]
    inventory_path = root / "reports" / "dataset_inventory.json"
    processed_inventory = []
    if inventory_path.exists():
        try:
            processed_inventory = json.loads(inventory_path.read_text())
        except (ValueError, OSError):
            processed_inventory = []
    return {
        "records": len(state.dataset),
        "real_records": state.quality.get("real_records", 0),
        "synthetic_records": state.quality.get("synthetic_records", 0),
        "quality": state.quality,
        "inventory": state.inventory,
        "processed_inventory": processed_inventory,
        "active_source_type": state.active_source_type,
        "source_types": state.quality.get("source_coverage", {}),
    }
@router.get("/data/quality-report")
def quality_report(): bootstrap(); return state.quality
@router.get("/data/inventory")
def data_inventory(): bootstrap(); return {"items":state.inventory,"sources":[
 {"name":"NSE India – Debt reports / corporate bond archives","url":"https://www.nseindia.com/all-reports-debt","status":"public catalogue identified; file download not performed by default","category":"Transactions and security-wise trades"},
 {"name":"SEBI – Corporate bond archives","url":"https://www.sebi.gov.in/debt/corpbondsarchives.html","status":"public archive identified; schema varies by period","category":"Corporate bond trades"},
 {"name":"RBI DBIE – Government securities market","url":"https://data.rbi.org.in/DBIE/","status":"public statistical portal identified; manual export may be required","category":"Benchmark yields"},
 {"name":"BSE – Debt market","url":"https://www.bseindia.com/markets/debt/debt_search.aspx","status":"public portal identified; download access varies","category":"Debt securities and trades"}]}
@router.post("/data/generate-synthetic")
def synthetic(n:int=600,seed:int=42,db:Session=Depends(get_db)):
    try: raw=generate_synthetic_bonds(n,seed); clean,rep=preprocess(raw)
    except Exception as e: raise HTTPException(400,str(e))
    _persist_dataset(clean,db,"Deterministic synthetic development dataset","Internal generator")
    with state.lock:
        state.dataset, state.quality = clean, rep
        _reset_active_model(clean["source_type"].unique().tolist())
    synthetic_dir=Path(__file__).resolve().parents[3]/"data"/"synthetic"; synthetic_dir.mkdir(parents=True,exist_ok=True)
    raw.to_csv(synthetic_dir/"synthetic_bond_observations.csv",index=False)
    processed_dir = Path(__file__).resolve().parents[3] / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    clean.to_csv(processed_dir / "active_dataset.csv", index=False)
    state.inventory=[{"name":"Deterministic synthetic development dataset","provider":"Internal generator","category":"Synthetic bond observations","format":"CSV","records":len(clean),"access_status":"generated","source_type":"synthetic","limitations":"Not actual market transactions; suitable for software validation only."}]
    return {"generated":len(clean),"source_type":"synthetic","seed":seed,"quality":rep}
@router.post("/data/upload")
async def upload(file:UploadFile=File(...),db:Session=Depends(get_db)):
    filename = Path(file.filename or "upload.csv").name
    name = filename.lower()
    allowed_extensions = {".csv", ".xlsx", ".xls", ".json"}
    if Path(name).suffix not in allowed_extensions:
        raise HTTPException(415, "Unsupported file type. Upload CSV, XLSX, XLS or JSON.")
    data=await file.read()
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(413, "File is larger than the 25 MB upload limit.")
    try:
        raw_dir=Path(__file__).resolve().parents[3]/"data"/"raw"; raw_dir.mkdir(parents=True,exist_ok=True)
        raw_path=raw_dir/f"{uuid4().hex}_{Path(name).name}"
        raw_path.write_bytes(data)
        df=pd.read_excel(BytesIO(data)) if name.endswith(('.xlsx','.xls')) else pd.read_json(BytesIO(data)) if name.endswith('.json') else pd.read_csv(BytesIO(data))
        if "source_type" not in df: df["source_type"]="unknown"
        clean,rep=preprocess(df)
        if len(clean)==0: raise ValueError("No valid rows after preprocessing")
        processed_dir=Path(__file__).resolve().parents[3]/"data"/"processed"; processed_dir.mkdir(parents=True,exist_ok=True)
        clean.to_csv(processed_dir/"active_dataset.csv",index=False)
        (Path(__file__).resolve().parents[3]/"reports"/"data_quality_report.json").write_text(json.dumps(rep,indent=2))
        _persist_dataset(clean,db,file.filename or "Uploaded dataset","User upload")
        with state.lock:
            state.dataset, state.quality = clean, rep
            _reset_active_model(clean["source_type"].unique().tolist())
        types=sorted(clean.get("source_type",pd.Series("unknown",index=clean.index)).astype(str).unique().tolist())
        state.inventory.append({"name":file.filename or "Uploaded dataset","provider":"User upload","category":"Bond observations","format":name.rsplit(".",1)[-1],"records":len(clean),"access_status":"uploaded","source_type":", ".join(types),"limitations":"User-provided file; validate license, source provenance and field semantics."})
        return {"filename":file.filename,"accepted":len(clean),"quality":rep,"source_types":types,"note":"Files without source_type are tagged unknown, not assumed to be real market trades."}
    except Exception as e: raise HTTPException(400,f"Could not ingest file: {e}")
@router.post("/data/collect")
def collect_catalogue():
    """Return verified public source catalogue; no restricted source is scraped."""
    return data_inventory()


@router.post("/data/build-real-observations")
def build_real_dataset(price_face_value_basis: float = Query(gt=0), db: Session = Depends(get_db)):
    """Build historical last-traded-price observations; quote basis is mandatory."""
    try:
        frame, report = build_real_observations(price_face_value_basis)
        clean, quality = preprocess(frame)
        if clean.empty:
            raise ValueError("No valid observations remain after preprocessing")
        active_path = Path(__file__).resolve().parents[3] / "data" / "processed" / "active_dataset.csv"
        active_path.parent.mkdir(parents=True, exist_ok=True)
        clean.to_csv(active_path, index=False)
        _persist_dataset(clean, db, "NSE/RBI historical last-trade observations", "Uploaded public datasets")
        with state.lock:
            state.dataset, state.quality = clean, quality
            _reset_active_model(clean["source_type"].unique().tolist())
            state.inventory = [{
                "name": "NSE/RBI historical last-trade observations",
                "provider": "Existing normalized public files",
                "category": "Historical last-traded-price observations",
                "format": "CSV",
                "records": int(len(clean)),
                "access_status": "built_from_uploaded_sources",
                "source_type": "REAL_PUBLIC",
                "limitations": "Historical last-trade snapshots, not current fair values or a full transaction tape.",
            }]
        return {"status": "built", "records": int(len(clean)), "quality": quality, "build_report": report}
    except FileNotFoundError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(422, f"Real observation build failed: {exc}")


@router.post("/data/collect-files")
def collect_public_files():
    """Download only verified direct file URLs listed in data/source_manifest.csv."""
    try:
        import sys
        root = Path(__file__).resolve().parents[3]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from scripts.collect_public_files import collect_manifest
        manifest = root / "data" / "source_manifest.csv"
        return {"results": collect_manifest(manifest)}
    except FileNotFoundError as exc:
        raise HTTPException(400, str(exc))


@router.post("/data/integrate-sources")
def integrate_public_sources():
    """Normalize the existing raw public files into data/processed and refresh reports."""
    try:
        import sys
        root = Path(__file__).resolve().parents[3]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from scripts.integrate_uploaded_datasets import main as integrate_main
        integrate_main()
        inventory_path = root / "reports" / "dataset_inventory.json"
        inventory = json.loads(inventory_path.read_text()) if inventory_path.exists() else []
        return {"status": "integrated", "datasets": inventory}
    except Exception as exc:
        raise HTTPException(422, f"Dataset integration failed: {exc}")

@router.post("/data/preprocess")
def preprocess_active(db:Session=Depends(get_db)):
    bootstrap()
    clean,rep=preprocess(state.dataset)
    _persist_dataset(clean,db)
    with state.lock:
        state.dataset, state.quality = clean, rep
        _reset_active_model(clean["source_type"].unique().tolist())
    processed_dir=Path(__file__).resolve().parents[3]/"data"/"processed"; processed_dir.mkdir(parents=True,exist_ok=True)
    clean.to_csv(processed_dir/"active_dataset.csv",index=False)
    (Path(__file__).resolve().parents[3]/"reports"/"data_quality_report.json").write_text(json.dumps(rep,indent=2))
    return {"processed_records":len(clean),"quality":rep}

@router.post("/bonds")
def create_bond(req:BondInput,db:Session=Depends(get_db)):
    existing=db.get(Bond,req.bond_id)
    if existing: raise HTTPException(409,"Bond identifier already exists")
    bond=Bond(id=req.bond_id,issuer=req.issuer,sector=req.sector,face_value=req.face_value,coupon_rate=req.coupon_rate,
      issue_date=req.as_of_date.isoformat(),maturity_date=req.maturity_date.isoformat(),frequency=req.frequency,rating=req.rating,
      currency=req.currency,seniority=req.seniority,source_type="user_supplied")
    db.add(bond); db.commit()
    return {"bond_id":bond.id,"created":True}

@router.get("/bonds/{bond_id}")
def bond_detail(bond_id:str,db:Session=Depends(get_db)):
    b=db.get(Bond,bond_id)
    if not b: raise HTTPException(404,"Bond not found")
    return {"bond_id":b.id,"issuer":b.issuer,"sector":b.sector,"face_value":b.face_value,"coupon_rate":b.coupon_rate,
      "issue_date":b.issue_date,"maturity_date":b.maturity_date,"frequency":b.frequency,"rating":b.rating,"currency":b.currency,"source_type":b.source_type}

@router.post("/models/train")
def train(source_type: str | None = Query(default=None)):
    bootstrap()
    available = sorted(state.dataset["source_type"].astype(str).str.upper().unique().tolist())
    selected_source = source_type.upper() if source_type else (
        available[0] if len(available) == 1 else None
    )
    if selected_source is None:
        raise HTTPException(
            400,
            f"Dataset contains multiple source types {available}; specify ?source_type=REAL_PUBLIC or SYNTHETIC to avoid mixing.",
        )
    if selected_source not in available:
        raise HTTPException(400, f"Source type {selected_source} is not present. Available: {available}")
    try:
        with state.lock:
            model.fit(state.dataset, source_type=selected_source)
            state.active_source_type = selected_source
        version = f"{model.model_name.replace(' ', '-')}-{uuid4().hex[:8]}"
        db = SessionLocal()
        try:
            db.query(ModelRegistry).update({ModelRegistry.active: False})
            db.add(ModelRegistry(
                model_name=model.model_name, version=version,
                metrics=model.metrics, active=True,
            ))
            db.add(CalibrationRun(
                model_version=version,
                method="Normalized split conformal absolute residual",
                calibration_count=model.calibrator.n,
                metrics=model.metrics.get("test_coverage", {}),
            ))
            db.commit()
            state.model_version = version
            state.persist_model()
        finally:
            db.close()
        return {
            "model": model.model_name, "version": version,
            "trained_source_type": selected_source, "metrics": model.metrics,
        }
    except Exception as exc:
        raise HTTPException(422, str(exc))
@router.get("/models")
def models(db: Session = Depends(get_db)):
    bootstrap()
    rows = db.scalars(select(ModelRegistry).order_by(ModelRegistry.id.desc()).limit(50)).all()
    return {
        "selected": model.model_name,
        "active_source_type": state.active_source_type,
        "metrics": model.metrics,
        "registry": [
            {"model_name": r.model_name, "version": r.version, "active": r.active, "metrics": r.metrics}
            for r in rows
        ],
    }
@router.get("/models/metrics")
def model_metrics(): bootstrap(); return model.metrics
@router.get("/models/{model_id}/metrics")
def model_metrics_by_id(model_id: str, db: Session = Depends(get_db)):
    bootstrap()
    if model_id in ("active", model.model_name.replace(" ", "-"), model.model_name):
        return {"model_id": model_id, "metrics": model.metrics, "active": True}
    record = db.scalars(
        select(ModelRegistry).where(ModelRegistry.version == model_id)
    ).first()
    if record is None:
        raise HTTPException(404, "Model version not found")
    return {
        "model_id": record.version,
        "model_name": record.model_name,
        "metrics": record.metrics,
        "active": record.active,
    }
@router.get("/bonds")
def bonds(
    response: Response,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    search: str | None = None,
    rating: str | None = None,
    liquidity_group: str | None = None,
    sort_by: str = Query(default="maturity_date"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
):
    bootstrap()
    frame = state.dataset.copy()
    if search:
        mask = (
            frame["bond_id"].astype(str).str.contains(search, case=False, na=False)
            | frame["issuer"].astype(str).str.contains(search, case=False, na=False)
            | frame["rating"].astype(str).str.contains(search, case=False, na=False)
        )
        frame = frame[mask]
    if rating:
        frame = frame[frame["rating"].astype(str).str.upper() == rating.upper()]
    if liquidity_group:
        frame = frame[
            frame["liquidity_group"].astype(str).str.upper() == liquidity_group.upper()
        ]
    allowed_sorts = {
        "bond_id", "issuer", "coupon_rate", "maturity_date",
        "face_value", "rating", "days_since_last_trade",
    }
    if sort_by not in allowed_sorts:
        raise HTTPException(400, f"sort_by must be one of {sorted(allowed_sorts)}")
    frame = frame.sort_values(
        sort_by, ascending=(sort_order == "asc"), na_position="last"
    )
    total = len(frame)
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Limit"] = str(limit)
    response.headers["X-Offset"] = str(offset)
    rows = frame.iloc[offset:offset+limit]
    return [{
        "bond_id": str(r.bond_id),
        "issuer": str(r.issuer),
        "coupon_rate": float(r.coupon_rate),
        "maturity_date": pd.to_datetime(r.maturity_date).date().isoformat(),
        "face_value": float(r.face_value),
        "rating": str(r.rating),
        "source_type": str(r.source_type),
        "currency": str(r.currency),
        "seniority": str(r.seniority),
        "last_transaction_date": pd.to_datetime(r.as_of_date).date().isoformat(),
        "days_since_last_trade": (
            None if pd.isna(r.days_since_last_trade) else float(r.days_since_last_trade)
        ),
        "liquidity_group": str(r.liquidity_group),
        "transaction_frequency": (
            None if pd.isna(r.transaction_frequency) else float(r.transaction_frequency)
        ),
    } for r in rows.itertuples()]
@router.get("/bonds/{bond_id}/comparables")
def comparables(bond_id: str):
    bootstrap()
    target_rows = state.dataset[state.dataset.bond_id.astype(str) == str(bond_id)]
    if target_rows.empty:
        raise HTTPException(404, "Bond not found in loaded dataset")
    target = target_rows.iloc[-1].to_dict()
    result = find_comparables(state.dataset, target)
    return result


@router.post("/valuation/predict")
def valuation(req: BondInput, db: Session = Depends(get_db)):
    bootstrap()
    if model.pipeline is None:
        raise HTTPException(409, "No trained model is available. Load at least 60 observations of one source type and train the model.")
    if req.frequency not in (1, 2, 4, 12):
        raise HTTPException(400, "frequency must be 1, 2, 4, or 12")
    if req.maturity_date <= req.as_of_date:
        raise HTTPException(400, "Maturity date must be after valuation date")
    if req.day_count_convention.upper() not in SUPPORTED_DAY_COUNTS:
        raise HTTPException(400, f"Supported day-count conventions: {SUPPORTED_DAY_COUNTS}")
    try:
        price_details = bond_price_details(
            req.face_value, req.coupon_rate, req.maturity_date, req.as_of_date,
            req.benchmark_yield, req.credit_spread, req.frequency,
            req.day_count_convention,
        )
        dcf = price_details["dirty_price"]
        row = {
            "bond_id": req.bond_id, "face_value": req.face_value,
            "coupon_rate": req.coupon_rate,
            "time_to_maturity_years": (req.maturity_date-req.as_of_date).days/365.25,
            "benchmark_yield": req.benchmark_yield,
            "credit_spread": req.credit_spread,
            "days_since_last_trade": req.days_since_last_trade,
            "frequency": req.frequency, "rating": req.rating,
            "sector": req.sector, "currency": req.currency,
            "seniority": req.seniority,
            "liquidity_group": (
                "ILLIQUID" if req.days_since_last_trade >= 90
                else "LOW" if req.days_since_last_trade >= 30
                else "MEDIUM" if req.days_since_last_trade >= 7 else "HIGH"
            ),
            "maturity_group": (
                "SHORT" if (req.maturity_date-req.as_of_date).days/365.25 < 3
                else "MEDIUM" if (req.maturity_date-req.as_of_date).days/365.25 < 7
                else "LONG"
            ),
            "maturity_date": req.maturity_date,
            "as_of_date": req.as_of_date,
        }
        ml = model.predict_ml(row)
        point = model.predict(row)
        intervals = model.intervals(point, req.face_value)
        intervals = {k: (max(0.0, v[0]), v[1]) for k, v in intervals.items()}

        peer_result = find_comparables(
            state.dataset,
            {**row, "maturity_date": req.maturity_date.isoformat()},
        )
        comp = peer_result.get("estimate")
        result = {
            "bond_id": req.bond_id,
            "as_of_date": req.as_of_date.isoformat(),
            "currency": req.currency,
            "point_estimate": point,
            "dcf_estimate": dcf,
            "ml_estimate": ml,
            "comparable_estimate": comp,
            "comparable_status": peer_result.get("status"),
            "comparables": peer_result.get("comparables", []),
            **price_details,
            "selected_model": model.model_name,
            "trained_source_type": state.active_source_type,
            "intervals": {
                k: {"lower": v[0], "upper": v[1], "width": v[1]-v[0]}
                for k, v in intervals.items()
            },
            "model_version": state.model_version,
            "calibration_version": state.calibration_version,
            "calibration": {
                "method": "Normalized split conformal absolute residual (scaled by face value)",
                "calibration_version": state.calibration_version,
                "calibration_records": model.calibrator.n,
                "nominal_levels": [80, 90, 95],
                "exchangeability_caveat": "Chronological financial observations may be dependent and non-exchangeable; empirical coverage must be monitored.",
            },
            "explanation": [
                "DCF is a dirty present-value estimate using benchmark yield plus supplied credit spread.",
                "Clean price is dirty price less accrued interest under the selected day-count convention.",
                "The ML estimate uses instrument, rating, sector, maturity and liquidity features.",
                "Comparable screening applies currency and known-seniority matching, then rating, maturity, coupon, sector and liquidity similarity; estimate is withheld when fewer than three peers pass.",
                "Intervals use held-out calibration residuals normalized by face value; they are prediction intervals, not guaranteed confidence intervals under arbitrary market shifts.",
            ],
        }
        db.add(Valuation(
            bond_id=req.bond_id, as_of_date=req.as_of_date.isoformat(),
            point_estimate=point, dcf_estimate=dcf,
            comparable_estimate=comp, ml_estimate=ml,
            lower_80=intervals["80"][0], upper_80=intervals["80"][1],
            lower_90=intervals["90"][0], upper_90=intervals["90"][1],
            lower_95=intervals["95"][0], upper_95=intervals["95"][1],
            model_version=state.model_version,
            calibration_version=state.calibration_version,
        ))
        db.commit()
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc))
@router.get("/valuation/history")
def valuation_history(
    response: Response,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    total = db.scalar(select(func.count()).select_from(Valuation)) or 0
    rows = db.scalars(
        select(Valuation).order_by(Valuation.id.desc()).offset(offset).limit(limit)
    ).all()
    response.headers["X-Total-Count"] = str(total)
    return [
        {"id": r.id, "bond_id": r.bond_id, "date": r.as_of_date,
         "point_estimate": r.point_estimate, "lower_90": r.lower_90,
         "upper_90": r.upper_90}
        for r in rows
    ]
@router.get("/uncertainty/metrics")
def uncertainty_metrics():
    bootstrap(); return {"calibration_records":model.calibrator.n,"nominal_intervals":[80,90,95],"calibration_method":"Split conformal absolute residual","test_metrics":model.metrics,"limitations":["Time dependence may violate exchangeability.","Synthetic-only calibration does not establish real-market coverage.","Regime shifts require recalibration and monitoring."]}

@router.post("/valuation/batch")
def batch_valuation(items:list[BondInput],db:Session=Depends(get_db)):
    if not items or len(items)>100: raise HTTPException(400,"Batch must contain 1 to 100 bonds")
    results=[]
    for item in items:
        results.append(valuation(item,db))
    return {"count":len(results),"results":results}

@router.get("/valuation/{valuation_id}")
def valuation_detail(valuation_id:int,db:Session=Depends(get_db)):
    v=db.get(Valuation,valuation_id)
    if not v: raise HTTPException(404,"Valuation not found")
    return {"id":v.id,"bond_id":v.bond_id,"as_of_date":v.as_of_date,"point_estimate":v.point_estimate,"dcf_estimate":v.dcf_estimate,
      "comparable_estimate":v.comparable_estimate,"ml_estimate":v.ml_estimate,"intervals":{"80":[v.lower_80,v.upper_80],"90":[v.lower_90,v.upper_90],"95":[v.lower_95,v.upper_95]},
      "model_version":v.model_version,"calibration_version":v.calibration_version}

@router.post("/uncertainty/calibrate")
def calibrate():
    bootstrap()
    if state.active_source_type is None:
        raise HTTPException(400, "Select one source type before calibration; mixed datasets are not calibrated together.")
    try:
        with state.lock:
            model.fit(state.dataset, source_type=state.active_source_type)
        state.calibration_version = f"normalized-split-conformal-{uuid4().hex[:8]}"
        state.model_version = f"{model.model_name.replace(' ', '-')}-{uuid4().hex[:8]}"
        state.persist_model()
        return {
            "calibration_records": model.calibrator.n,
            "calibration_version": state.calibration_version,
            "trained_source_type": state.active_source_type,
            "metrics": model.metrics,
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc))

@router.post("/uncertainty/predict")
def uncertainty_predict(req:BondInput,db:Session=Depends(get_db)):
    return valuation(req,db)

@router.post("/evaluation/run")
def run_evaluation():
    bootstrap()
    if model.pipeline is None:
        raise HTTPException(409, "Train a source-specific model before running evaluation.")
    dtype = state.active_source_type or "mixed"
    db=SessionLocal()
    try:
        db.add(EvaluationResult(model_version=model.model_name,dataset_type=dtype,metrics=model.metrics)); db.commit()
    finally: db.close()
    return {"status":"completed","dataset_type":dtype,"metrics":model.metrics,
      "caveat":"The held-out test partition is for evaluation only and was not used to fit the model or conformal quantiles."}

@router.get("/evaluation/results")
def evaluation_results(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
    bootstrap()
    rows = db.scalars(
        select(EvaluationResult).order_by(EvaluationResult.id.desc()).limit(limit)
    ).all()
    return {
        "current_metrics": model.metrics,
        "history": [
            {"id": row.id, "model_version": row.model_version,
             "dataset_type": row.dataset_type, "metrics": row.metrics,
             "created_at": row.created_at}
            for row in rows
        ],
    }
