"""Transparent comparable-bond screening shared by API endpoints."""
from __future__ import annotations
import pandas as pd


def _known(value):
    return value is not None and str(value).strip().lower() not in {"", "unknown", "nan", "none"}


def find_comparables(
    frame: pd.DataFrame,
    target: dict,
    *,
    min_peers: int = 3,
    min_similarity: float = 0.45,
    limit: int = 5,
):
    if frame.empty:
        return {"comparables": [], "estimate": None, "status": "insufficient_data"}

    candidates = frame.copy()
    target_id = target.get("bond_id")
    if target_id is not None and "bond_id" in candidates:
        candidates = candidates[candidates["bond_id"].astype(str) != str(target_id)]

    # Never compare instruments across currencies. If target seniority is known,
    # require an exact match rather than silently crossing capital structure.
    target_currency = target.get("currency", "INR")
    if _known(target_currency) and "currency" in candidates:
        candidates = candidates[candidates["currency"].astype(str) == str(target_currency)]
    target_seniority = target.get("seniority")
    if _known(target_seniority) and "seniority" in candidates:
        candidates = candidates[
            candidates["seniority"].astype(str).str.lower()
            == str(target_seniority).lower()
        ]

    tm = float(target.get("time_to_maturity_years", 0) or 0)
    tc = float(target.get("coupon_rate", 0) or 0)
    tr = str(target.get("rating", "UNKNOWN"))
    ts = str(target.get("sector", "UNKNOWN"))
    target_liq = str(target.get("liquidity_group", "UNKNOWN"))

    rating_score = candidates["rating"].astype(str).eq(tr).astype(float)
    maturity_score = (
        1.0 - (pd.to_numeric(candidates["time_to_maturity_years"], errors="coerce") - tm)
        .abs().fillna(float("inf")) / max(tm, 2.0)
    ).clip(0, 1)
    coupon_score = (
        1.0 - (pd.to_numeric(candidates["coupon_rate"], errors="coerce") - tc)
        .abs().fillna(float("inf"))
    ).clip(0, 1)
    sector_score = candidates.get(
        "sector", pd.Series("UNKNOWN", index=candidates.index)
    ).astype(str).eq(ts).astype(float)
    liquidity_score = candidates.get(
        "liquidity_group", pd.Series("UNKNOWN", index=candidates.index)
    ).astype(str).eq(target_liq).astype(float)

    # If rating or sector is unknown, do not give a false positive match score.
    rating_weight = 0.35 if _known(tr) else 0.0
    sector_weight = 0.10 if _known(ts) else 0.0
    liquidity_weight = 0.10 if _known(target_liq) else 0.0
    maturity_weight, coupon_weight = 0.30, 0.15
    total_weight = rating_weight + maturity_weight + coupon_weight + sector_weight + liquidity_weight
    score = (
        rating_score * rating_weight
        + maturity_score * maturity_weight
        + coupon_score * coupon_weight
        + sector_score * sector_weight
        + liquidity_score * liquidity_weight
    ) / total_weight
    candidates = candidates.assign(similarity=score)
    candidates = candidates[
        candidates["similarity"].ge(float(min_similarity))
        & candidates["price"].notna()
        & candidates["face_value"].gt(0)
    ].sort_values("similarity", ascending=False).head(limit)

    records = []
    for row in candidates.to_dict("records"):
        records.append({
            "bond_id": str(row.get("bond_id")),
            "rating": str(row.get("rating", "UNKNOWN")),
            "coupon_rate": float(row.get("coupon_rate", 0)),
            "maturity_date": pd.to_datetime(row.get("maturity_date")).date().isoformat(),
            "observed_price": float(row["price"]),
            "similarity": float(row["similarity"]),
            "source_type": str(row.get("source_type", "UNKNOWN")),
            "currency": str(row.get("currency", "INR")),
            "seniority": str(row.get("seniority", "Unknown")),
        })

    if len(records) < min_peers:
        return {
            "comparables": records,
            "estimate": None,
            "status": "insufficient_comparables",
            "required_peers": min_peers,
            "available_peers": len(records),
            "minimum_similarity": min_similarity,
        }

    # Median of peer price-to-face ratios, weighted by similarity; robust to outliers.
    peer = candidates.copy()
    ratios = peer["price"].astype(float) / peer["face_value"].astype(float)
    weights = peer["similarity"].astype(float).clip(lower=1e-6)
    ordered = ratios.sort_values().index
    cumulative = weights.loc[ordered].cumsum()
    median_idx = cumulative[cumulative >= weights.sum() / 2].index[0]
    ratio_median = float(ratios.loc[median_idx])
    estimate = ratio_median * float(target.get("face_value", 0))
    return {
        "comparables": records,
        "estimate": float(estimate),
        "status": "ok",
        "required_peers": min_peers,
        "available_peers": len(records),
        "minimum_similarity": min_similarity,
    }
