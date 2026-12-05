
from datetime import date

import numpy as np
import pandas as pd
import pytest

from pandas.testing import assert_frame_equal

from src.backend.valuation.dcf import dcf_price
from src.backend.uncertainty.conformal import SplitConformalRegressor
from src.backend.data_ingestion.synthetic import generate_synthetic_bonds
from src.backend.ml.train import (
    ValuationModel,
    NUM,
    CAT,
    _chronological_split,
)


def test_valuation_requires_valid_bond():
    with pytest.raises(ValueError):
        dcf_price(
            0, 0.08,
            date(2028, 1, 1),
            date(2026, 1, 1),
            0.05, 0.01,
        )


def test_intervals_contain_point_for_finite_symmetric_radius():
    calibrator = SplitConformalRegressor()

    calibrated = calibrator.calibrate(
        [98, 101, 102, 99, 100],
        [100, 100, 100, 100, 100],
    )

    lower, upper = calibrated.interval(100, 0.2)

    assert lower <= 100 <= upper


def test_calibration_is_nonempty_and_finite():
    with pytest.raises(ValueError):
        SplitConformalRegressor().calibrate([], [])


def test_uncertainty_intervals_are_nested():
    calibrator = SplitConformalRegressor()

    calibrated = calibrator.calibrate(
        [98, 101, 102, 99, 100, 97, 103],
        [100, 100, 100, 100, 100, 100, 100],
    )

    lower_80, upper_80 = calibrated.interval(100, 0.20)
    lower_90, upper_90 = calibrated.interval(100, 0.10)
    lower_95, upper_95 = calibrated.interval(100, 0.05)

    assert lower_95 <= lower_90 <= lower_80
    assert upper_80 <= upper_90 <= upper_95

    assert lower_80 <= 100 <= upper_80
    assert lower_90 <= 100 <= upper_90
    assert lower_95 <= 100 <= upper_95


def test_higher_credit_spread_does_not_increase_bond_price():
    maturity = date(2029, 1, 1)
    valuation_date = date(2026, 1, 1)

    price_low_spread = dcf_price(
        1000, 0.08, maturity, valuation_date, 0.05, 0.01
    )

    price_high_spread = dcf_price(
        1000, 0.08, maturity, valuation_date, 0.05, 0.03
    )

    assert price_high_spread < price_low_spread


def test_synthetic_generation_is_deterministic_for_same_seed():
    first = generate_synthetic_bonds(n=100, seed=42)
    second = generate_synthetic_bonds(n=100, seed=42)

    assert_frame_equal(first, second)


def test_model_training_is_deterministic():
    data = generate_synthetic_bonds(n=120, seed=42)

    model_one = ValuationModel().fit(
        data,
        source_type="synthetic",
    )

    model_two = ValuationModel().fit(
        data,
        source_type="synthetic",
    )

    assert model_one.model_name == model_two.model_name

    predictions_one = np.array([
        model_one.predict(row)
        for row in data.tail(10).to_dict("records")
    ])

    predictions_two = np.array([
        model_two.predict(row)
        for row in data.tail(10).to_dict("records")
    ])

    np.testing.assert_allclose(
        predictions_one,
        predictions_two,
        rtol=1e-10,
        atol=1e-8,
    )


def test_chronological_split_has_no_future_date_leakage():
    dates = pd.date_range(
        "2025-01-01",
        periods=100,
        freq="D",
    )

    frame = pd.DataFrame({
        "as_of_date": dates,
        "price": range(100),
    })

    train, calibration, test = _chronological_split(frame)

    assert train["as_of_date"].is_monotonic_increasing
    assert calibration["as_of_date"].is_monotonic_increasing
    assert test["as_of_date"].is_monotonic_increasing

    assert train["as_of_date"].max() < calibration["as_of_date"].min()
    assert calibration["as_of_date"].max() < test["as_of_date"].min()

    assert set(train["as_of_date"]).isdisjoint(
        set(calibration["as_of_date"])
    )

    assert set(train["as_of_date"]).isdisjoint(
        set(test["as_of_date"])
    )

    assert set(calibration["as_of_date"]).isdisjoint(
        set(test["as_of_date"])
    )


def test_target_and_observation_date_are_not_model_features():
    feature_columns = set(NUM + CAT)

    assert "price" not in feature_columns
    assert "as_of_date" not in feature_columns
