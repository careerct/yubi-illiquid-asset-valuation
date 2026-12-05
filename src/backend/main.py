from fastapi import FastAPI
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from .database import Base, engine, SessionLocal
from .models.entities import Bond, Transaction, Issuer, CreditRating, DatasetRecord, ModelRegistry, CalibrationRun, PreprocessingRun
from .api.routes import router
from .services import state

@asynccontextmanager
async def lifespan(app):
    startup()
    yield

app=FastAPI(title="Yubi Illiquid Asset Valuation Engine",version="1.0.0",description="Bond valuation with split-conformal prediction intervals",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in __import__('os').getenv('CORS_ORIGINS','http://localhost:5173').split(',')],allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
app.include_router(router)
def startup():
    Base.metadata.create_all(bind=engine)
    df=state.bootstrap()
    db=SessionLocal()
    try:
        if db.query(Bond).count()==0:
            for r in df.to_dict('records'):
                db.add(Bond(id=r['bond_id'],issuer=r['issuer'],sector=r['sector'],face_value=float(r['face_value']),coupon_rate=float(r['coupon_rate']),issue_date=r['issue_date'],maturity_date=r['maturity_date'].date().isoformat(),frequency=int(r['frequency']),rating=r['rating'],currency='INR',source_type='synthetic'))
                db.add(Transaction(bond_id=r['bond_id'],trade_date=r['as_of_date'].date().isoformat(),price=float(r['price']),volume=float(r['volume']),source_type='synthetic'))
                db.add(CreditRating(bond_id=r['bond_id'],agency='Synthetic generator',rating=r['rating'],rating_date=r['as_of_date'].date().isoformat()))
            for name,sector in df[['issuer','sector']].drop_duplicates().itertuples(index=False,name=None):
                db.add(Issuer(name=name,sector=sector))
            db.commit()
        if db.query(DatasetRecord).count()==0:
            db.add(DatasetRecord(name='Deterministic synthetic development dataset',provider='Internal generator',source_type='synthetic',file_format='CSV',record_count=len(df),access_status='generated',limitations='Not actual market transactions.'))
            db.add(PreprocessingRun(dataset_id=None,quality_report=state.quality))
        if db.query(ModelRegistry).count()==0:
            db.add(ModelRegistry(model_name=state.model.model_name,version='initial-v1',metrics=state.model.metrics,active=True))
            db.add(CalibrationRun(model_version='initial-v1',method='Normalized split conformal absolute residual',calibration_count=state.model.calibrator.n,metrics=state.model.metrics.get('test_coverage',{})))
        active=db.query(ModelRegistry).filter(ModelRegistry.active==True).order_by(ModelRegistry.id.desc()).first()
        if active: state.model_version=active.version
        db.commit()
    finally: db.close()
@app.get("/")
def root(): return {"application":"Yubi Illiquid Asset Valuation Engine","docs":"/docs","health":"/api/health"}
