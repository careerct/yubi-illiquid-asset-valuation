from fastapi.testclient import TestClient
from src.backend.main import app

def test_health_and_valuation():
    with TestClient(app) as c:
        assert c.get('/api/health').status_code==200
        r=c.post('/api/valuation/predict',json={"bond_id":"TEST-1","face_value":1000,"coupon_rate":.08,"maturity_date":"2029-12-04","frequency":2,"rating":"A","benchmark_yield":.065,"credit_spread":.014,"as_of_date":"2026-12-04"})
        assert r.status_code==200, r.text
        d=r.json(); assert d['point_estimate']>0 and d['intervals']['90']['lower']<=d['point_estimate']<=d['intervals']['90']['upper']
        assert d['dirty_price'] == d['clean_price'] + d['accrued_interest']
        assert d['day_count_convention'] == 'ACT/365F'



def test_dashboard_analytics_and_paginated_bonds():
    with TestClient(app) as c:
        analytics = c.get("/api/dashboard/analytics")
        assert analytics.status_code == 200
        assert "rating_distribution" in analytics.json()
        bonds = c.get("/api/bonds?limit=5&offset=0")
        assert bonds.status_code == 200
        assert len(bonds.json()) <= 5
        assert int(bonds.headers["x-total-count"]) >= len(bonds.json())
