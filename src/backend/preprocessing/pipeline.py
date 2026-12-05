"""Financial observation validation and feature engineering.

Raw values are never silently converted to zero. Source labels are canonicalized,
outliers are flagged (not deleted), and unknown liquidity remains UNKNOWN.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REQUIRED = {
    "bond_id", "face_value", "coupon_rate", "maturity_date",
    "rating", "price", "as_of_date",
}

SOURCE_ALIASES = {
    "REAL": "REAL_PUBLIC",
    "REAL_PUBLIC": "REAL_PUBLIC",
    "PUBLIC": "REAL_PUBLIC",
    "PUBLIC_REAL": "REAL_PUBLIC",
    "SYNTHETIC": "SYNTHETIC",
    "SYNTH": "SYNTHETIC",
    "GENERATED": "SYNTHETIC",
    "USER_SUPPLIED": "USER_SUPPLIED",
    "UNKNOWN": "UNKNOWN",
    "NONE": "UNKNOWN",
    "NAN": "UNKNOWN",
}


def normalize_source_type(value) -> str:
    if pd.isna(value):
        return "UNKNOWN"
    raw = str(value).strip().upper().replace("-", "_").replace(" ", "_")
    return SOURCE_ALIASES.get(raw, raw or "UNKNOWN")


def classify_liquidity(days_since_last_trade):
    """Conservative operational buckets; unknown data is never called liquid."""
    if pd.isna(days_since_last_trade):
        return "UNKNOWN"
    days = max(0.0, float(days_since_last_trade))
    if days >= 90:
        return "ILLIQUID"
    if days >= 30:
        return "LOW"
    if days >= 7:
        return "MEDIUM"
    return "HIGH"


def classify_maturity(years):
    if pd.isna(years):
        return "UNKNOWN"
    years = float(years)
    if years < 3:
        return "SHORT"
    if years < 7:
        return "MEDIUM"
    return "LONG"


def preprocess(df: pd.DataFrame):
    if not isinstance(df, pd.DataFrame):
        raise TypeError("preprocess expects a pandas DataFrame")
    raw_count = len(df)
    missing_schema = sorted(REQUIRED - set(df.columns))
    if missing_schema:
        raise ValueError(f"Missing required columns: {missing_schema}")

    out = df.copy()
    defaults = {
        "issuer": "Unknown issuer",
        "sector": "Other",
        "frequency": 2,  # documented fallback for legacy uploads; prefer explicit frequency
        "currency": "INR",
        "seniority": "Unknown",
        "source_type": "UNKNOWN",
        "days_since_last_trade": np.nan,
        "benchmark_yield": np.nan,
        "credit_spread": np.nan,
        "transaction_frequency": np.nan,
    }
    for col, value in defaults.items():
        if col not in out:
            out[col] = value

    out["bond_id"] = out["bond_id"].astype("string").str.strip()
    out["source_type"] = out["source_type"].map(normalize_source_type)
    out["as_of_date"] = pd.to_datetime(out["as_of_date"], errors="coerce")
    out["maturity_date"] = pd.to_datetime(out["maturity_date"], errors="coerce")

    numeric_cols = [
        "face_value", "coupon_rate", "price", "frequency",
        "days_since_last_trade", "benchmark_yield", "credit_spread",
        "transaction_frequency",
    ]
    for col in numeric_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    valid = (
        out["bond_id"].notna()
        & out["bond_id"].str.len().gt(0)
        & out["as_of_date"].notna()
        & out["maturity_date"].notna()
    )
    for col in ["face_value", "coupon_rate", "price"]:
        valid &= out[col].notna() & np.isfinite(out[col])
    valid &= (
        (out["face_value"] > 0)
        & (out["price"] > 0)
        & (out["coupon_rate"] >= 0)
        & (out["coupon_rate"] <= 1)
        & (out["maturity_date"] > out["as_of_date"])
        & out["frequency"].isin([1, 2, 4, 12])
    )

    rejected = out.loc[~valid].copy()
    clean = out.loc[valid].copy()
    duplicate_mask = clean.duplicated(
        subset=["bond_id", "as_of_date", "price"], keep="first"
    )
    duplicate_count = int(duplicate_mask.sum())
    clean = clean.loc[~duplicate_mask].copy()

    clean["frequency"] = clean["frequency"].astype(int)
    clean["time_to_maturity_years"] = (
        clean["maturity_date"] - clean["as_of_date"]
    ).dt.days / 365.25
    clean["price_to_face"] = clean["price"] / clean["face_value"]
    clean["days_since_last_trade"] = clean["days_since_last_trade"].where(
        clean["days_since_last_trade"].ge(0)
    )
    clean["liquidity_group"] = clean["days_since_last_trade"].map(classify_liquidity)
    clean["is_illiquid"] = clean["liquidity_group"].eq("ILLIQUID")
    clean["maturity_group"] = clean["time_to_maturity_years"].map(classify_maturity)

    ratio = clean["price_to_face"]
    outlier_count = 0
    if len(clean) >= 4:
        q1, q3 = ratio.quantile([0.25, 0.75])
        iqr = q3 - q1
        flagged = (ratio < q1 - 1.5 * iqr) | (ratio > q3 + 1.5 * iqr)
        outlier_count = int(flagged.sum())
        clean["price_outlier_flag"] = flagged
    else:
        clean["price_outlier_flag"] = False

    source_counts = clean["source_type"].value_counts(dropna=False).to_dict()
    report = {
        "raw_records": int(raw_count),
        "accepted_records": int(len(clean)),
        "rejected_records": int(len(rejected)),
        "duplicate_records": duplicate_count,
        "outlier_records_flagged_not_removed": outlier_count,
        "real_records": int(source_counts.get("REAL_PUBLIC", 0)),
        "synthetic_records": int(source_counts.get("SYNTHETIC", 0)),
        "unknown_source_records": int(source_counts.get("UNKNOWN", 0)),
        "source_coverage": {str(k): int(v) for k, v in source_counts.items()},
        "liquidity_coverage": {
            str(k): int(v) for k, v in clean["liquidity_group"].value_counts().items()
        },
        "missing_values": {str(k): int(v) for k, v in df.isna().sum().items()},
        "date_min": str(clean["as_of_date"].min().date()) if len(clean) else None,
        "date_max": str(clean["as_of_date"].max().date()) if len(clean) else None,
        "assumptions": [
            "Legacy uploads without frequency default to semiannual (2); provide frequency explicitly for production use.",
            "Missing days-since-last-trade is UNKNOWN and is not imputed as zero.",
            "Outliers are flagged, not automatically removed.",
            "Unknown source labels are not treated as real transactions.",
            "ILLIQUID operational classification uses at least 90 days since last trade.",
        ],
    }
    return clean, report
