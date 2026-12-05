from datetime import date, timedelta
import numpy as np, pandas as pd
RATINGS=["AAA","AA","A","BBB","BB","B"]
SPREAD={"AAA":.006,"AA":.009,"A":.014,"BBB":.023,"BB":.045,"B":.075}
SECTORS=["Financials","Infrastructure","Manufacturing","Energy","Telecom"]
def generate_synthetic_bonds(n=600, seed=42):
    if n < 30: raise ValueError("Generate at least 30 records for train/calibration/test separation")
    rng=np.random.default_rng(seed); today=date.today(); rows=[]
    for i in range(n):
        rating=RATINGS[int(rng.integers(0,len(RATINGS)))]
        years=float(rng.uniform(.5,10)); maturity=today+timedelta(days=int(years*365.25))
        coupon=float(rng.uniform(.055,.12)); benchmark=float(rng.uniform(.055,.075)); spread=SPREAD[rating]+float(rng.normal(0,.003))
        face=float(rng.choice([1000,10000,100000])); freq=int(rng.choice([1,2,4]))
        # Snapshot dates are staggered backward; target is a synthetic theoretical dirty price.
        asof=today-timedelta(days=int(rng.integers(0,720)))
        if maturity<=asof: maturity=asof+timedelta(days=180)
        from ..valuation.dcf import dcf_price
        fair=dcf_price(face,coupon,maturity,asof,benchmark,spread,freq)
        # Small heteroscedastic quote noise; explicitly synthetic, not a real trade.
        noise=float(rng.normal(0,face*(.004 + .0008*years + .02*(rating in ["BB","B"]))))
        observed=max(1.0,fair+noise)
        rows.append({"bond_id":f"SYN-{i+1:05d}","issuer":f"Synthetic Issuer {i%75+1:03d}","sector":SECTORS[i%len(SECTORS)],
          "face_value":face,"coupon_rate":coupon,"issue_date":(asof-timedelta(days=365)).isoformat(),"maturity_date":maturity.isoformat(),
          "frequency":freq,"rating":rating,"currency":"INR","seniority":"Senior Unsecured","benchmark_yield":benchmark,
          "credit_spread":spread,"as_of_date":asof.isoformat(),"price":observed,"volume":float(rng.lognormal(8,1)),
          "days_since_last_trade":int(rng.integers(15,240)),"source_type":"synthetic"})
    return pd.DataFrame(rows)
