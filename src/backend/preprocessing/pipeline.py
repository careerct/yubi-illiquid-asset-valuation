import pandas as pd, numpy as np
REQUIRED={"bond_id","face_value","coupon_rate","maturity_date","rating","price","as_of_date"}
def preprocess(df: pd.DataFrame):
    raw=len(df); missing=sorted(REQUIRED-set(df.columns))
    if missing: raise ValueError(f"Missing required columns: {missing}")
    out=df.copy()
    defaults={"issuer":"Unknown issuer","sector":"Other","frequency":2,"currency":"INR","seniority":"Unknown","source_type":"unknown","days_since_last_trade":90}
    for col,val in defaults.items():
        if col not in out: out[col]=val
    out["as_of_date"]=pd.to_datetime(out["as_of_date"],errors="coerce")
    out["maturity_date"]=pd.to_datetime(out["maturity_date"],errors="coerce")
    numeric=["face_value","coupon_rate","price"]
    for c in numeric: out[c]=pd.to_numeric(out[c],errors="coerce")
    valid=out["as_of_date"].notna() & out["maturity_date"].notna()
    for c in numeric: valid &= out[c].notna() & np.isfinite(out[c])
    valid &= (out.face_value>0)&(out.price>0)&(out.coupon_rate>=0)&(out.maturity_date>out.as_of_date)
    valid &= pd.to_numeric(out["frequency"],errors="coerce").isin([1,2,4,12])
    rejected=out.loc[~valid].copy(); clean=out.loc[valid].copy()
    dup=clean.duplicated(subset=["bond_id","as_of_date","price"],keep="first"); duplicate_count=int(dup.sum()); clean=clean.loc[~dup].copy()
    clean["time_to_maturity_years"]=(clean.maturity_date-clean.as_of_date).dt.days/365.25
    clean["price_to_face"] = clean.price/clean.face_value
    clean["days_since_last_trade"] = pd.to_numeric(clean.get("days_since_last_trade",pd.Series(90,index=clean.index)),errors="coerce").fillna(90)
    clean["frequency"] = pd.to_numeric(clean["frequency"],errors="coerce").fillna(2).astype(int)
    outlier_count=0
    if len(clean)>=4:
        ratio=clean.price/clean.face_value; q1,q3=ratio.quantile([.25,.75]); iqr=q3-q1
        outlier_count=int(((ratio<q1-1.5*iqr)|(ratio>q3+1.5*iqr)).sum())
    source_series=clean.get("source_type",pd.Series("unknown",index=clean.index)).astype(str)
    report={"raw_records":raw,"accepted_records":len(clean),"rejected_records":len(rejected),"duplicate_records":duplicate_count,"outlier_records_flagged_not_removed":outlier_count,
            "real_records":int((source_series=="real").sum()),
            "synthetic_records":int((source_series=="synthetic").sum()),"source_coverage":source_series.value_counts().to_dict(),
            "missing_values":{k:int(v) for k,v in df.isna().sum().items()},"date_min":str(clean.as_of_date.min().date()) if len(clean) else None,
            "date_max":str(clean.as_of_date.max().date()) if len(clean) else None}
    return clean,report
