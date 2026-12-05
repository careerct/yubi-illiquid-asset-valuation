from datetime import date
import pandas as pd
import pytest

from src.backend.preprocessing.pipeline import preprocess, normalize_source_type
from src.backend.valuation.dcf import bond_price_details, year_fraction
from src.backend.valuation.comparables import find_comparables
from src.backend.data_ingestion.real_observations import _approx_ytm, _normalize_rating


def _frame(rows):
    return pd.DataFrame(rows)


def test_source_aliases_and_counts_are_canonical():
    df = _frame([
        {"bond_id":"r1","face_value":100,"coupon_rate":.08,"maturity_date":"2030-01-01",
         "rating":"A","price":99,"as_of_date":"2026-01-01","source_type":"REAL_PUBLIC"},
        {"bond_id":"r2","face_value":100,"coupon_rate":.08,"maturity_date":"2030-01-01",
         "rating":"A","price":99,"as_of_date":"2026-01-02","source_type":"real"},
        {"bond_id":"s1","face_value":100,"coupon_rate":.08,"maturity_date":"2030-01-01",
         "rating":"A","price":99,"as_of_date":"2026-01-03","source_type":"synthetic"},
    ])
    clean, report = preprocess(df)
    assert set(clean.source_type) == {"REAL_PUBLIC", "SYNTHETIC"}
    assert report["real_records"] == 2
    assert report["synthetic_records"] == 1
    assert normalize_source_type(None) == "UNKNOWN"


def test_missing_trade_age_is_not_assumed_liquid_or_illiquid():
    df = _frame([{
        "bond_id":"r1","face_value":100,"coupon_rate":.08,"maturity_date":"2030-01-01",
        "rating":"A","price":99,"as_of_date":"2026-01-01","source_type":"REAL_PUBLIC"
    }])
    clean, _ = preprocess(df)
    assert clean.iloc[0].liquidity_group == "UNKNOWN"
    assert not bool(clean.iloc[0].is_illiquid)


def test_clean_dirty_price_identity_and_coupon_dates():
    result = bond_price_details(
        1000, .08, date(2028, 12, 4), date(2026, 9, 4),
        .06, .01, 2, "ACT/365F"
    )
    assert result["dirty_price"] == pytest.approx(
        result["clean_price"] + result["accrued_interest"]
    )
    assert result["previous_coupon_date"] is not None
    assert result["next_coupon_date"] is not None


def test_supported_day_count_conventions():
    start, end = date(2024, 1, 1), date(2025, 1, 1)
    assert year_fraction(start, end, "ACT/365F") == pytest.approx(366/365)
    assert year_fraction(start, end, "ACT/360") == pytest.approx(366/360)
    assert year_fraction(start, end, "30/360") == pytest.approx(1.0)
    assert year_fraction(start, end, "ACT/ACT") == pytest.approx(1.0)


def test_comparables_requires_minimum_peer_count():
    frame = pd.DataFrame([
        {"bond_id":f"b{i}","rating":"A","time_to_maturity_years":4.0,
         "coupon_rate":.08,"sector":"Infra","currency":"INR",
         "seniority":"Senior","liquidity_group":"ILLIQUID",
         "price":99+i,"face_value":100,"maturity_date":"2030-01-01",
         "source_type":"REAL_PUBLIC"}
        for i in range(3)
    ])
    target = {"bond_id":"target","rating":"A","time_to_maturity_years":4.1,
              "coupon_rate":.08,"sector":"Infra","currency":"INR",
              "seniority":"Senior","liquidity_group":"ILLIQUID","face_value":100}
    assert find_comparables(frame.iloc[:2], target)["status"] == "insufficient_comparables"
    assert find_comparables(frame, target)["status"] == "ok"


def test_approximate_ytm_and_rating_normalization():
    assert _approx_ytm(100, 100, .05, 5, 2) == pytest.approx(.05, abs=1e-5)
    assert _normalize_rating("CRISIL AAA/Stable, ICRA AAA/Stable") == "AAA"
    assert _normalize_rating("AAA/Stable, AA+/Negative") == "UNKNOWN"
