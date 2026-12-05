"""Build historical last-traded-price observations from existing normalized files.

This does NOT turn primary issuance records into secondary trades and does not
claim that a stale last-traded price is a current fair value. Price quote basis
must be confirmed by the operator from the NSE source documentation.
"""
from __future__ import annotations

from pathlib import Path
import json
import re

import numpy as np
import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[3]
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"


def _frequency(value):
    if pd.isna(value):
        return None
    text = str(value).strip().lower()
    mapping = {
        "yearly": 1, "annual": 1, "annually": 1,
        "half yearly": 2, "half-yearly": 2, "semi annual": 2,
        "semi-annual": 2, "quarterly": 4, "monthly": 12,
        "1": 1, "2": 2, "4": 4, "12": 12,
    }
    return mapping.get(text)


def _approx_ytm(price, face, coupon_rate, years, frequency):
    """Approximate annual nominal YTM using regular coupon periods."""
    if years <= 0 or price <= 0 or face <= 0:
        return np.nan
    n = max(1, int(np.ceil(years * frequency)))
    coupon = face * coupon_rate / frequency
    periods = np.arange(1, n + 1, dtype=float)
    amounts = np.full(n, coupon, dtype=float)
    amounts[-1] += face

    def objective(y):
        if 1 + y / frequency <= 0:
            return np.inf
        return float(np.sum(amounts / ((1 + y / frequency) ** periods)) - price)

    try:
        return float(brentq(objective, -0.95 * frequency, 5.0, maxiter=500))
    except (ValueError, RuntimeError, OverflowError):
        return np.nan


def _normalize_rating(value):
    if value is None or pd.isna(value):
        return "UNKNOWN"
    text = str(value).upper()
    grades = re.findall(
        r"(?<![A-Z0-9])(?:AAA|AA\+|AA-|AA|A\+|A-|A|BBB\+|BBB-|BBB|BB\+|BB-|BB|B\+|B-|B|C|D|A1\+|A1|A2\+|A2|A3|A4)(?![A-Z0-9])",
        text,
    )
    unique = sorted(set(g.replace("\\", "") for g in grades))
    return unique[0] if len(unique) == 1 else "UNKNOWN"


def build_real_observations(price_face_value_basis: float):
    if not np.isfinite(price_face_value_basis) or price_face_value_basis <= 0:
        raise ValueError("price_face_value_basis must be a positive finite number")

    bond_path = PROCESSED / "bond_master.csv"
    rates_path = PROCESSED / "market_rates.csv"
    debt_path = PROCESSED / "debt_list.csv"
    if not bond_path.exists() or not rates_path.exists():
        raise FileNotFoundError(
            "Run scripts/integrate_uploaded_datasets.py first; bond_master.csv "
            "and market_rates.csv are required."
        )

    bonds = pd.read_csv(bond_path, low_memory=False)
    rates = pd.read_csv(rates_path)
    for col in ["last_traded_date", "maturity_date"]:
        bonds[col] = pd.to_datetime(bonds[col], errors="coerce")
    for col in ["last_traded_price_inr", "coupon_rate_pct"]:
        bonds[col] = pd.to_numeric(bonds[col], errors="coerce")
    bonds["frequency"] = bonds["coupon_frequency"].map(_frequency)
    bonds["isin"] = bonds["isin"].astype("string").str.upper().str.strip()

    rates["observation_date"] = pd.to_datetime(rates["observation_date"], errors="coerce")
    rates["maturity_years"] = pd.to_numeric(rates["maturity_years"], errors="coerce")
    rates["yield_decimal"] = pd.to_numeric(rates["yield_decimal"], errors="coerce")
    rates = rates.dropna(
        subset=["observation_date", "maturity_years", "yield_decimal"]
    ).sort_values("observation_date")

    debt_map = {}
    if debt_path.exists():
        debt = pd.read_csv(debt_path, low_memory=False)
        if {"isin", "credit_rating"}.issubset(debt.columns):
            debt["isin"] = debt["isin"].astype("string").str.upper().str.strip()
            debt = debt.dropna(subset=["isin"]).drop_duplicates("isin", keep="last")
            debt_map = {
                str(row["isin"]): {
                    "rating": _normalize_rating(row.get("credit_rating")),
                    "rating_raw": (
                        str(row.get("credit_rating"))
                        if pd.notna(row.get("credit_rating")) else None
                    ),
                    "face_value": pd.to_numeric(
                        row.get("face_value_inr"), errors="coerce"
                    ),
                    "issuer": (
                        str(row.get("issuer_name")).strip()
                        if pd.notna(row.get("issuer_name"))
                        else None
                    ),
                }
                for row in debt.to_dict("records")
            }

    rows, rejected = [], {}
    def reject(reason):
        rejected[reason] = rejected.get(reason, 0) + 1

    for row in bonds.to_dict("records"):
        trade_date = row.get("last_traded_date")
        maturity = row.get("maturity_date")
        raw_price = row.get("last_traded_price_inr")
        coupon_pct = row.get("coupon_rate_pct")
        frequency = row.get("frequency")

        if pd.isna(trade_date):
            reject("missing_last_traded_date"); continue
        if pd.isna(maturity) or maturity <= trade_date:
            reject("missing_or_matured_bond"); continue
        if pd.isna(raw_price) or raw_price <= 0:
            reject("missing_or_invalid_last_traded_price"); continue
        if pd.isna(coupon_pct) or coupon_pct < 0:
            reject("missing_coupon_rate"); continue
        if frequency not in (1, 2, 4, 12):
            reject("unsupported_or_missing_coupon_frequency"); continue

        isin = str(row.get("isin") or "").strip()
        matched = debt_map.get(isin, {})
        debt_face = matched.get("face_value")
        face = (
            float(debt_face)
            if debt_face is not None and pd.notna(debt_face) and float(debt_face) > 0
            else float(price_face_value_basis)
        )
        # NSE price is quoted per the explicitly confirmed basis. Convert it to
        # the instrument denomination where that denomination is available.
        price = float(raw_price) * face / float(price_face_value_basis)
        coupon_rate = float(coupon_pct) / 100.0
        years = (maturity - trade_date).days / 365.25

        eligible = rates[rates["observation_date"] <= trade_date]
        if eligible.empty:
            reject("no_prior_benchmark_observation"); continue
        benchmark_date = eligible["observation_date"].max()
        curve = eligible[eligible["observation_date"] == benchmark_date].sort_values(
            "maturity_years"
        )
        if (
            len(curve) < 2
            or years < curve["maturity_years"].min()
            or years > curve["maturity_years"].max()
        ):
            reject("maturity_outside_available_benchmark_curve"); continue

        benchmark = float(np.interp(
            years, curve["maturity_years"], curve["yield_decimal"]
        ))
        ytm = _approx_ytm(price, face, coupon_rate, years, int(frequency))
        if not np.isfinite(ytm):
            reject("approximate_ytm_solver_failed"); continue

        rows.append({
            "bond_id": isin if isin and isin.lower() != "<na>" else str(row["security_id"]),
            "issuer": matched.get("issuer") or str(row.get("issue_name") or "Unknown issuer"),
            "sector": "UNKNOWN",
            "face_value": face,
            "coupon_rate": coupon_rate,
            "issue_date": row.get("issue_date"),
            "maturity_date": maturity.date().isoformat(),
            "frequency": int(frequency),
            "rating": matched.get("rating", "UNKNOWN"),
            "rating_raw": matched.get("rating_raw"),
            "currency": "INR",
            "seniority": "UNKNOWN",
            "benchmark_yield": benchmark,
            "credit_spread": float(ytm - benchmark),
            "as_of_date": trade_date.date().isoformat(),
            "price": price,
            "days_since_last_trade": np.nan,
            "transaction_frequency": np.nan,
            "source_type": "REAL_PUBLIC",
            "source_name": "NSE WDM last-traded-price security master",
            "source_filename": str(row.get("original_filename", "bond_master.csv")),
            "benchmark_observation_date": benchmark_date.date().isoformat(),
            "raw_nse_price": float(raw_price),
            "price_face_value_basis": float(price_face_value_basis),
            "face_value_source": (
                "debt_list_face_value" if debt_face is not None
                and pd.notna(debt_face) and float(debt_face) > 0
                else "confirmed_quote_basis_fallback"
            ),
            "approximate_ytm": float(ytm),
            "price_observation_type": "historical_last_trade_snapshot",
        })

    result = pd.DataFrame(rows)
    if result.empty:
        raise ValueError(
            "No valid real observations could be built. Inspect the rejection "
            "counts, source columns and verified price quote basis."
        )
    result = result.drop_duplicates(
        subset=["bond_id", "as_of_date", "price"], keep="last"
    )
    output = PROCESSED / "real_bond_observations.csv"
    result.to_csv(output, index=False)

    REPORTS.mkdir(parents=True, exist_ok=True)
    report = {
        "output_file": str(output.relative_to(ROOT)),
        "records_written": int(len(result)),
        "source_type": "REAL_PUBLIC",
        "price_face_value_basis_confirmed_by_operator": float(price_face_value_basis),
        "date_min": str(result["as_of_date"].min()),
        "date_max": str(result["as_of_date"].max()),
        "rating_coverage": {
            str(k): int(v) for k, v in result["rating"].value_counts().items()
        },
        "rejected_records_by_reason": rejected,
        "limitations": [
            "NSE WDM source is a security-master last-traded-price snapshot, not a full secondary-market transaction tape.",
            "The quote face-value basis must be confirmed from the NSE source documentation before running this builder.",
            "The price is a historical last-traded price at as_of_date, not a current fair value.",
            "Days-since-last-trade and transaction frequency remain UNKNOWN because a complete trade history is not present.",
            "Credit ratings are joined only by exact ISIN from the uploaded debt list; unknown ratings remain UNKNOWN.",
            "YTM and credit spread are approximate regular-coupon estimates; clean/dirty quote treatment and irregular stubs require instrument-level terms.",
            "Primary issuance and CARE payment-disclosure files are not used as secondary-market price labels or rating histories.",
            "Only benchmark observations on or before the last trade date are used.",
        ],
    }
    (REPORTS / "real_observation_build_report.json").write_text(
        json.dumps(report, indent=2)
    )
    return result, report
