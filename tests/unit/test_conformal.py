import pytest
from src.backend.uncertainty.conformal import SplitConformalRegressor

def test_absolute_residual_quantile_and_interval():
    c=SplitConformalRegressor().calibrate([10,12,14,16],[9,10,13,15])
    assert c.quantile(.5)==pytest.approx(1)
    lo,hi=c.interval(100,.5); assert lo<=100<=hi

def test_finite_sample_infinite_bound():
    c=SplitConformalRegressor().calibrate([1,2],[1,2])
    assert c.quantile(.01)==float('inf')

def test_invalid_alpha_rejected():
    c=SplitConformalRegressor().calibrate([1],[1])
    with pytest.raises(ValueError): c.quantile(1)
