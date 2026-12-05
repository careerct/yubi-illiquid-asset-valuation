import numpy as np, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.base import clone
from ..uncertainty.conformal import SplitConformalRegressor

NUM=["face_value","coupon_rate","time_to_maturity_years","benchmark_yield","credit_spread","days_since_last_trade","frequency"]
CAT=["rating","sector"]
class ValuationModel:
    def __init__(self): self.pipeline=None; self.calibrator=SplitConformalRegressor(); self.model_name="untrained"; self.metrics={}; self.use_dcf=False
    def fit(self, df):
        frame=df.copy().sort_values("as_of_date")
        has_dcf_inputs=("benchmark_yield" in frame.columns and "credit_spread" in frame.columns and
                        frame[["benchmark_yield","credit_spread"]].notna().all().all())
        for c in NUM:
            if c not in frame: frame[c]=0.0
        for c in CAT:
            if c not in frame: frame[c]="Unknown"
        n=len(frame)
        if n<60: raise ValueError("At least 60 observations are required for chronological train/calibration/test split")
        i1=int(n*.65); i2=int(n*.82)
        train,cal,test=frame.iloc[:i1],frame.iloc[i1:i2],frame.iloc[i2:]
        pre=ColumnTransformer([("num",Pipeline([("imp",SimpleImputer(strategy="median")),("scale",StandardScaler())]),NUM),
          ("cat",Pipeline([("imp",SimpleImputer(strategy="most_frequent")),("ohe",OneHotEncoder(handle_unknown="ignore"))]),CAT)])
        candidates={"Linear Regression":LinearRegression(),"Random Forest":RandomForestRegressor(n_estimators=120,min_samples_leaf=2,max_features=.9,random_state=42,n_jobs=-1),
                    "Gradient Boosting":GradientBoostingRegressor(n_estimators=100,max_depth=2,learning_rate=.04,loss="huber",random_state=42)}
        best=None; best_mae=float("inf"); reports={}; self.use_dcf=False
        Xtr=train[NUM+CAT]; ytr=train.price.astype(float); Xcal=cal[NUM+CAT]; ycal=cal.price.astype(float); Xtest=test[NUM+CAT]; ytest=test.price.astype(float)
        for name,est in candidates.items():
            pipe=Pipeline([("pre",clone(pre)),("model",est)]); pipe.fit(Xtr,ytr)
            pred=pipe.predict(Xcal); mae=mean_absolute_error(ycal,pred); reports[name]={"calibration_mae":float(mae)}
            if mae<best_mae: best,best_mae,bestname=pipe,mae,name
        # Include a transparent DCF baseline in model selection; no arbitrary fusion weights.
        dcf_cal=self._dcf_frame(cal)
        dcf_available=has_dcf_inputs and bool(np.isfinite(dcf_cal).all())
        dcf_mae=mean_absolute_error(ycal,dcf_cal) if dcf_available else float("inf")
        reports["DCF baseline"]={"calibration_mae":float(dcf_mae) if dcf_available else None,"eligible":dcf_available}
        if dcf_available and dcf_mae < best_mae:
            self.pipeline=best; self.use_dcf=True; self.model_name="DCF baseline"; selected_cal=dcf_cal
        else:
            self.pipeline=best; self.use_dcf=False; self.model_name=bestname; selected_cal=best.predict(Xcal)
        # Calibration set remains separate from model fitting and test evaluation.
        self.calibrator.calibrate(ycal / cal.face_value.to_numpy(dtype=float), selected_cal / cal.face_value.to_numpy(dtype=float))
        p=self._dcf_frame(test) if self.use_dcf else self.pipeline.predict(Xtest)
        test_scale=test.face_value.to_numpy(dtype=float)
        normalized_scores=self.calibrator.scores
        coverage={}
        for alpha in (.2,.1,.05):
            q=self.calibrator.quantile(alpha)*test_scale
            coverage[str(int((1-alpha)*100))]={"nominal":1-alpha,"empirical":float(np.mean((ytest.to_numpy()>=p-q)&(ytest.to_numpy()<=p+q))),"mean_width":float(np.mean(2*q))}
        self.metrics={"selected_model":self.model_name,"model_comparison":reports,"test_mae":float(mean_absolute_error(ytest,p)),
          "test_rmse":float(np.sqrt(mean_squared_error(ytest,p))),"test_r2":float(r2_score(ytest,p)) if len(test)>1 else None,
          "test_coverage":coverage,"train_records":len(train),"calibration_records":len(cal),"test_records":len(test),
          "test_period_start":str(test.as_of_date.min()),"test_period_end":str(test.as_of_date.max())}
        return self
    def _dcf_frame(self, frame):
        from datetime import date
        from ..valuation.dcf import dcf_price
        out=[]
        for r in frame.to_dict("records"):
            maturity=pd.to_datetime(r["maturity_date"]).date(); asof=pd.to_datetime(r["as_of_date"]).date()
            benchmark=r.get("benchmark_yield"); spread=r.get("credit_spread")
            if benchmark is None or spread is None or pd.isna(benchmark) or pd.isna(spread):
                out.append(float("nan")); continue
            out.append(dcf_price(float(r["face_value"]),float(r["coupon_rate"]),maturity,asof,
                float(benchmark),float(spread),int(r.get("frequency",2))))
        return np.asarray(out,dtype=float)
    def predict(self, row):
        if self.model_name == "untrained": raise RuntimeError("Train model first")
        if self.use_dcf:
            return float(self._dcf_frame(pd.DataFrame([row]))[0])
        x=pd.DataFrame([row])
        for c in NUM+CAT:
            if c not in x: x[c]=0.0 if c in NUM else "Unknown"
        return float(self.pipeline.predict(x[NUM+CAT])[0])
    def predict_ml(self, row):
        if self.pipeline is None: raise RuntimeError("ML model is not trained")
        x=pd.DataFrame([row])
        for c in NUM+CAT:
            if c not in x: x[c]=0.0 if c in NUM else "Unknown"
        return float(self.pipeline.predict(x[NUM+CAT])[0])
    def intervals(self, p, scale=1.0):
        if scale <= 0: raise ValueError("scale must be positive")
        return {str(int((1-a)*100)):tuple(v*scale for v in self.calibrator.interval(p/scale,a)) for a in (.2,.1,.05)}
