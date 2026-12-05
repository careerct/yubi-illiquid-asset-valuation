from datetime import date
import pytest
from src.backend.valuation.dcf import dcf_price,bond_cashflows

def test_zero_coupon_discounted_principal():
    p=dcf_price(1000,0,date(2027,12,4),date(2026,12,4),.05,0,1)
    assert p==pytest.approx(1000/1.05,rel=.002)
def test_cashflows_include_principal():
    f=bond_cashflows(1000,.08,date(2028,12,4),date(2026,12,4),2)
    assert f[-1][1]==pytest.approx(1040)
def test_invalid_maturity_rejected():
    with pytest.raises(ValueError): dcf_price(1000,.08,date(2026,1,1),date(2026,2,1),.05,.01)
