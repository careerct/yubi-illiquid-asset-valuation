from src.backend.ml.train import ValuationModel
from src.backend.data_ingestion.synthetic import generate_synthetic_bonds
from src.backend.preprocessing.pipeline import preprocess


def test_model_reports_test_metrics_by_rating_liquidity_and_maturity():
    raw = generate_synthetic_bonds(120, 123)
    clean, _ = preprocess(raw)
    model = ValuationModel().fit(clean, source_type="SYNTHETIC")
    groups = model.metrics["group_metrics"]
    assert "credit_rating" in groups
    assert "liquidity_group" in groups
    assert "maturity_group" in groups
    assert "time_period" in groups
    assert "80" in model.metrics["test_coverage"]
    assert "median_width" in model.metrics["test_coverage"]["90"]
