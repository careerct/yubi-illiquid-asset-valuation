from datetime import date
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import json
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from ..database import get_db, SessionLocal
from ..models.entities import Bond, Transaction, Valuation, DatasetRecord, PreprocessingRun, ModelRegistry, CalibrationRun, EvaluationResult, AuditLog, CreditRating
from ..services import state
from ..services.state import bootstrap, model
from ..data_ingestion.synthetic import generate_synthetic_bonds
from ..preprocessing.pipeline import preprocess
from ..valuation.dcf import dcf_price

router=APIRouter(prefix="/api")

def _persist_dataset(frame:pd.DataFrame,db:Session,dataset_name="Active dataset",provider="User upload"):
    """Replace the active demo dataset atomically; source_type remains explicit."""
    try:
        db.query(Transaction).delete(synchronize_session=False)
        db.query(Bond).delete(synchronize_session=False)
        for r in frame.drop_duplicates(subset=["bond_id"],keep="last").to_dict("records"):
            maturity=pd.to_datetime(r["maturity_date"]).date().isoformat()
            issue=pd.to_datetime(r.get("issue_date",r["as_of_date"])).date().isoformat()
            db.add(Bond(id=str(r["bond_id"]),issuer=str(r.get("issuer","Unknown issuer")),sector=str(r.get("sector","Other")),
                face_value=float(r["face_value"]),coupon_rate=float(r["coupon_rate"]),issue_date=issue,maturity_date=maturity,
                frequency=int(r.get("frequency",2)),rating=str(r["rating"]),currency=str(r.get("currency","INR")),
                seniority=str(r.get("seniority","Unknown")),source_type=str(r.get("source_type","unknown"))))
        for r in frame.to_dict("records"):
            db.add(Transaction(bond_id=str(r["bond_id"]),trade_date=pd.to_datetime(r["as_of_date"]).date().isoformat(),
                price=float(r["price"]),volume=float(r.get("volume",0) or 0),source_type=str(r.get("source_type","unknown"))))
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

@router.get("/health")
def health(): return {"status":"ok","database":"connected","model_trained":model.pipeline is not None,"version":"1.0.0"}
@router.get("/config")
def config(): return {"currency":"INR","supported_frequencies":[1,2,4,12],"interval_levels":[80,90,95],"model":model.model_name}
@router.get("/dashboard/summary")
def summary(db:Session=Depends(get_db)):
    bootstrap(); return {"bonds":db.scalar(select(func.count()).select_from(Bond)) or 0,"transactions":db.scalar(select(func.count()).select_from(Transaction)) or 0,
      "valuations":db.scalar(select(func.count()).select_from(Valuation)) or 0,"illiquid_bonds":db.scalar(select(func.count()).select_from(Bond)) or 0,
      "model":model.model_name,"metrics":model.metrics,"quality":state.quality}
@router.get("/data/summary")
def data_summary():
    bootstrap(); return {"records":len(state.dataset),"real_records":state.quality.get("real_records",0),"synthetic_records":state.quality.get("synthetic_records",0),"quality":state.quality,"inventory":state.inventory}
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
    with state.lock: state.dataset,state.quality=clean,rep; model.pipeline=None
    synthetic_dir=Path(__file__).resolve().parents[3]/"data"/"synthetic"; synthetic_dir.mkdir(parents=True,exist_ok=True)
    raw.to_csv(synthetic_dir/"synthetic_bond_observations.csv",index=False)
    state.inventory=[{"name":"Deterministic synthetic development dataset","provider":"Internal generator","category":"Synthetic bond observations","format":"CSV","records":len(clean),"access_status":"generated","source_type":"synthetic","limitations":"Not actual market transactions; suitable for software validation only."}]
    return {"generated":len(clean),"source_type":"synthetic","seed":seed,"quality":rep}
@router.post("/data/upload")
async def upload(file:UploadFile=File(...),db:Session=Depends(get_db)):
    name=(file.filename or "upload.csv").lower(); data=await file.read()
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
        with state.lock: state.dataset,state.quality=clean,rep; model.pipeline=None
        types=sorted(clean.get("source_type",pd.Series("unknown",index=clean.index)).astype(str).unique().tolist())
        state.inventory.append({"name":file.filename or "Uploaded dataset","provider":"User upload","category":"Bond observations","format":name.rsplit(".",1)[-1],"records":len(clean),"access_status":"uploaded","source_type":", ".join(types),"limitations":"User-provided file; validate license, source provenance and field semantics."})
        return {"filename":file.filename,"accepted":len(clean),"quality":rep,"source_types":types,"note":"Files without source_type are tagged unknown, not assumed to be real market trades."}
    except Exception as e: raise HTTPException(400,f"Could not ingest file: {e}")
@router.post("/data/collect")
def collect_catalogue():
    """Return verified public source catalogue; no restricted source is scraped."""
    return data_inventory()

@router.post("/data/preprocess")
def preprocess_active(db:Session=Depends(get_db)):
    bootstrap()
    clean,rep=preprocess(state.dataset)
    _persist_dataset(clean,db)
    with state.lock: state.dataset,state.quality=clean,rep; model.pipeline=None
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
def train():
    bootstrap()
    try:
        with state.lock: model.fit(state.dataset)
        version=f"{model.model_name.replace(' ','-')}-{uuid4().hex[:8]}"
        db=SessionLocal()
        try:
            db.query(ModelRegistry).update({ModelRegistry.active:False})
            db.add(ModelRegistry(model_name=model.model_name,version=version,metrics=model.metrics,active=True))
            db.add(CalibrationRun(model_version=version,method="Normalized split conformal absolute residual",calibration_count=model.calibrator.n,metrics=model.metrics.get("test_coverage",{})))
            db.commit()
            state.model_version=version
        finally: db.close()
        return {"model":model.model_name,"version":version,"metrics":model.metrics}
    except Exception as e: raise HTTPException(400,str(e))
@router.get("/models")
def models(): bootstrap(); return {"selected":model.model_name,"metrics":model.metrics}
@router.get("/models/metrics")
def model_metrics(): bootstrap(); return model.metrics
@router.get("/models/{model_id}/metrics")
def model_metrics_by_id(model_id:str):
    bootstrap()
    if model_id not in ("active",model.model_name.replace(" ","-"),model.model_name): raise HTTPException(404,"Model version not found")
    return {"model_id":model_id,"metrics":model.metrics}
@router.get("/bonds")
def bonds(limit:int=100,db:Session=Depends(get_db)):
    bootstrap(); rows=db.scalars(select(Bond).limit(min(max(limit,1),500))).all()
    if rows: return [{"bond_id":x.id,"issuer":x.issuer,"coupon_rate":x.coupon_rate,"maturity_date":x.maturity_date,"face_value":x.face_value,"rating":x.rating,"source_type":x.source_type} for x in rows]
    return [{"bond_id":r.bond_id,"issuer":r.issuer,"coupon_rate":r.coupon_rate,"maturity_date":r.maturity_date,"face_value":r.face_value,"rating":r.rating,"source_type":r.source_type} for r in state.dataset.head(limit).to_dict("records")]
@router.get("/bonds/{bond_id}/comparables")
def comparables(bond_id:str,db:Session=Depends(get_db)):
    bootstrap(); target=state.dataset[state.dataset.bond_id==bond_id]
    if target.empty: raise HTTPException(404,"Bond not found in loaded dataset")
    t=target.iloc[0]; frame=state.dataset[state.dataset.bond_id!=bond_id].copy()
    frame["score"]=((frame.rating==t.rating)*.45 + (1-(frame.time_to_maturity_years-t.time_to_maturity_years).abs()/max(t.time_to_maturity_years,1)).clip(0,1)*.30 + (1-(frame.coupon_rate-t.coupon_rate).abs()).clip(0,1)*.15 + (frame.sector==t.sector)*.10)
    out=frame.sort_values("score",ascending=False).head(5)
    return {"comparables":[{"bond_id":r.bond_id,"rating":r.rating,"coupon_rate":r.coupon_rate,"maturity_date":r.maturity_date.date().isoformat(),"observed_price":r.price,"similarity":float(r.score),"source_type":r.source_type} for r in out.itertuples()],"estimate":float((out.price/out.face_value).median()*t.face_value) if len(out) else None}
@router.post("/valuation/predict")
def valuation(req:BondInput,db:Session=Depends(get_db)):
    bootstrap()
    if req.frequency not in (1,2,4,12): raise HTTPException(400,"frequency must be 1, 2, 4, or 12")
    if req.maturity_date<=req.as_of_date: raise HTTPException(400,"Maturity date must be after valuation date")
    try:
        dcf=dcf_price(req.face_value,req.coupon_rate,req.maturity_date,req.as_of_date,req.benchmark_yield,req.credit_spread,req.frequency)
        row={"face_value":req.face_value,"coupon_rate":req.coupon_rate,"time_to_maturity_years":(req.maturity_date-req.as_of_date).days/365.25,
             "benchmark_yield":req.benchmark_yield,"credit_spread":req.credit_spread,"days_since_last_trade":req.days_since_last_trade,"frequency":req.frequency,"rating":req.rating,"sector":req.sector}
        ml=model.predict_ml(row)
        selected=model.predict({**row,"maturity_date":req.maturity_date,"as_of_date":req.as_of_date})
        # Select the empirically validated candidate; never blend with arbitrary weights.
        point=selected
        intervals=model.intervals(point,req.face_value)
        intervals={k:(max(0.0,v[0]),v[1]) for k,v in intervals.items()}
        # Compare against loaded observations only when a valid rating/maturity/coupon peer exists.
        peers=state.dataset[(state.dataset.rating==req.rating)&((state.dataset.time_to_maturity_years-row['time_to_maturity_years']).abs()<=2)]
        comp=float((peers.price/peers.face_value).median()*req.face_value) if len(peers)>=3 else None
        result={"bond_id":req.bond_id,"as_of_date":req.as_of_date.isoformat(),"currency":req.currency,"point_estimate":point,"dcf_estimate":dcf,"ml_estimate":ml,"selected_model":model.model_name,
          "comparable_estimate":comp,"intervals":{k:{"lower":v[0],"upper":v[1],"width":v[1]-v[0]} for k,v in intervals.items()},
          "model_version":state.model_version,"calibration_version":state.calibration_version,
          "calibration":{"method":"Normalized split conformal absolute residual (scaled by face value)","calibration_version":state.calibration_version,"calibration_records":model.calibrator.n,"nominal_levels":[80,90,95],"exchangeability_caveat":"Chronological financial observations may be dependent and non-exchangeable; empirical coverage must be monitored."},
          "explanation":["DCF uses benchmark yield plus supplied credit spread.","ML prediction uses instrument, rating, sector, maturity and liquidity features.","Intervals use held-out residuals normalized by face value and are scaled back to INR; lower bounds respect non-negative bond prices. They are not guaranteed confidence intervals under market regime shifts."]}
        db.add(Valuation(bond_id=req.bond_id,as_of_date=req.as_of_date.isoformat(),point_estimate=point,dcf_estimate=dcf,comparable_estimate=comp,ml_estimate=ml,
          lower_80=intervals['80'][0],upper_80=intervals['80'][1],lower_90=intervals['90'][0],upper_90=intervals['90'][1],lower_95=intervals['95'][0],upper_95=intervals['95'][1],model_version=state.model_version,calibration_version=state.calibration_version))
        db.commit(); return result
    except ValueError as e: raise HTTPException(400,str(e))
@router.get("/valuation/history")
def valuation_history(limit:int=50,db:Session=Depends(get_db)):
    rows=db.scalars(select(Valuation).order_by(Valuation.id.desc()).limit(min(max(limit,1),200))).all()
    return [{"id":r.id,"bond_id":r.bond_id,"date":r.as_of_date,"point_estimate":r.point_estimate,"lower_90":r.lower_90,"upper_90":r.upper_90} for r in rows]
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
    with state.lock: model.fit(state.dataset)
    state.calibration_version=f"normalized-split-conformal-{uuid4().hex[:8]}"
    return {"calibration_records":model.calibrator.n,"calibration_version":state.calibration_version,"metrics":model.metrics}

@router.post("/uncertainty/predict")
def uncertainty_predict(req:BondInput,db:Session=Depends(get_db)):
    return valuation(req,db)

@router.post("/evaluation/run")
def run_evaluation():
    bootstrap()
    dtype="synthetic" if state.quality.get("synthetic_records",0)>0 else "uploaded"
    db=SessionLocal()
    try:
        db.add(EvaluationResult(model_version=model.model_name,dataset_type=dtype,metrics=model.metrics)); db.commit()
    finally: db.close()
    return {"status":"completed","dataset_type":dtype,"metrics":model.metrics,
      "caveat":"The held-out test partition is for evaluation only and was not used to fit the model or conformal quantiles."}

@router.get("/evaluation/results")
def evaluation_results():
    bootstrap(); return model.metrics
