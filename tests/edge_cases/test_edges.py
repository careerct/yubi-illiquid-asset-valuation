from datetime import date
import pytest
from src.backend.valuation.dcf import dcf_price

def test_unsupported_frequency_rejected():
    with pytest.raises(ValueError): dcf_price(1000,.08,date(2028,1,1),date(2026,1,1),.05,.01,3)

def test_negative_yield_out_of_domain_rejected():
    with pytest.raises(ValueError): dcf_price(1000,.08,date(2028,1,1),date(2026,1,1),-1.0,0)
