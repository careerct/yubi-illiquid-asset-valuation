from datetime import date
from dateutil.relativedelta import relativedelta

def bond_cashflows(face_value: float, coupon_rate: float, maturity_date: date, as_of: date, frequency: int = 2):
    if face_value <= 0 or coupon_rate < 0 or frequency not in (1, 2, 4, 12):
        raise ValueError("Invalid face value, coupon rate, or payment frequency")
    if maturity_date <= as_of:
        raise ValueError("Maturity date must be after valuation date")
    months = 12 // frequency
    # Approximate remaining regular coupon schedule; payment times use ACT/365 year fractions.
    dates=[]; d=maturity_date
    while d > as_of:
        dates.append(d); d=d-relativedelta(months=months)
    dates.sort()
    flows=[]
    for dt in dates:
        t=(dt-as_of).days/365.0
        amount=face_value*coupon_rate/frequency
        if dt == maturity_date: amount += face_value
        flows.append((t, amount, dt))
    return flows

def dcf_price(face_value: float, coupon_rate: float, maturity_date: date, as_of: date,
              benchmark_yield: float, credit_spread: float, frequency: int = 2):
    """Dirty PV using periodic nominal compounding; ACT/365 time fractions.
    Benchmark and spread are decimal annual rates. Clean price adjustment requires accrued interest.
    """
    y=benchmark_yield+credit_spread
    if y <= -0.99: raise ValueError("Discount yield is outside supported domain")
    flows=bond_cashflows(face_value,coupon_rate,maturity_date,as_of,frequency)
    pv=sum(cf/(1+y/frequency)**(t*frequency) for t,cf,_ in flows)
    return float(pv)
