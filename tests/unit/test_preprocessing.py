import pandas as pd,pytest
from src.backend.preprocessing.pipeline import preprocess

def test_invalid_rows_rejected_not_zero_filled():
    d=pd.DataFrame([{"bond_id":"x","face_value":1000,"coupon_rate":.08,"maturity_date":"2028-01-01","rating":"A","price":None,"as_of_date":"2026-01-01"}])
    clean,report=preprocess(d); assert len(clean)==0 and report['rejected_records']==1

def test_missing_schema_rejected():
    with pytest.raises(ValueError): preprocess(pd.DataFrame([{"bond_id":"x"}]))

def test_invalid_frequency_is_rejected():
    d=pd.DataFrame([{"bond_id":"x","face_value":1000,"coupon_rate":.08,"maturity_date":"2028-01-01","rating":"A","price":1000,"as_of_date":"2026-01-01","frequency":3}])
    clean,report=preprocess(d); assert len(clean)==0 and report['rejected_records']==1
