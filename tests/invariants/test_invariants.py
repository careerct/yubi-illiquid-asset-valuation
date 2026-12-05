from datetime import date
import pytest
from src.backend.valuation.dcf import dcf_price
from src.backend.uncertainty.conformal import SplitConformalRegressor

def test_valuation_requires_valid_bond():
    with pytest.raises(ValueError): dcf_price(0,.08,date(2028,1,1),date(2026,1,1),.05,.01)

def test_intervals_contain_point_for_finite_symmetric_radius():
    c=SplitConformalRegressor().calibrate([98,101,102,99,100],[100,100,100,100,100])
    lo,hi=c.interval(100,.2); assert lo<=100<=hi

def test_calibration_is_nonempty_and_finite():
    with pytest.raises(ValueError): SplitConformalRegressor().calibrate([],[])
