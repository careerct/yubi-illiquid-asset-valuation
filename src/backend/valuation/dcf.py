"""Transparent fixed-rate bond cash-flow and price calculations.

Supported day-count conventions:
- ACT/365F
- ACT/360
- 30/360 (US-style simplified)
- ACT/ACT ISDA

Cash flows are generated on a regular schedule by stepping backward from maturity.
Irregular stub periods are not inferred without an explicit contractual schedule.
"""
from __future__ import annotations

import calendar
from datetime import date
from dateutil.relativedelta import relativedelta

SUPPORTED_FREQUENCIES = (1, 2, 4, 12)
SUPPORTED_DAY_COUNTS = ("ACT/365F", "ACT/360", "30/360", "ACT/ACT")


def year_fraction(start: date, end: date, convention: str = "ACT/365F") -> float:
    if end < start:
        return -year_fraction(end, start, convention)
    convention = convention.upper()
    if convention == "ACT/365F":
        return (end - start).days / 365.0
    if convention == "ACT/360":
        return (end - start).days / 360.0
    if convention == "30/360":
        d1 = min(start.day, 30)
        d2 = end.day
        if d1 == 30:
            d2 = min(d2, 30)
        return (
            (end.year - start.year) * 360
            + (end.month - start.month) * 30
            + (d2 - d1)
        ) / 360.0
    if convention == "ACT/ACT":
        # ISDA split-year convention.
        total = 0.0
        cursor = start
        while cursor < end:
            year_end = date(cursor.year + 1, 1, 1)
            segment_end = min(end, year_end)
            denominator = 366.0 if calendar.isleap(cursor.year) else 365.0
            total += (segment_end - cursor).days / denominator
            cursor = segment_end
        return total
    raise ValueError(f"Unsupported day-count convention: {convention}")


def coupon_dates(maturity_date: date, as_of: date, frequency: int):
    if frequency not in SUPPORTED_FREQUENCIES:
        raise ValueError("frequency must be 1, 2, 4, or 12")
    months = 12 // frequency
    dates = [maturity_date]
    cursor = maturity_date
    # Generate previous dates through the most recent coupon before as_of.
    while cursor > as_of:
        cursor = cursor - relativedelta(months=months)
        dates.append(cursor)
    return sorted(dates)


def bond_cashflows(
    face_value: float,
    coupon_rate: float,
    maturity_date: date,
    as_of: date,
    frequency: int = 2,
    day_count_convention: str = "ACT/365F",
):
    if face_value <= 0 or coupon_rate < 0 or frequency not in SUPPORTED_FREQUENCIES:
        raise ValueError("Invalid face value, coupon rate, or payment frequency")
    if maturity_date <= as_of:
        raise ValueError("Maturity date must be after valuation date")
    if day_count_convention.upper() not in SUPPORTED_DAY_COUNTS:
        raise ValueError(f"Unsupported day-count convention: {day_count_convention}")

    dates = [d for d in coupon_dates(maturity_date, as_of, frequency) if d > as_of]
    flows = []
    for payment_date in dates:
        t = year_fraction(as_of, payment_date, day_count_convention)
        amount = face_value * coupon_rate / frequency
        if payment_date == maturity_date:
            amount += face_value
        flows.append((t, amount, payment_date))
    return flows


def accrued_interest(
    face_value: float,
    coupon_rate: float,
    maturity_date: date,
    as_of: date,
    frequency: int = 2,
    day_count_convention: str = "ACT/365F",
):
    if face_value <= 0 or coupon_rate < 0 or frequency not in SUPPORTED_FREQUENCIES:
        raise ValueError("Invalid face value, coupon rate, or payment frequency")
    if as_of >= maturity_date:
        return 0.0, None, None

    months = 12 // frequency
    dates = coupon_dates(maturity_date, as_of, frequency)
    previous = max((d for d in dates if d <= as_of), default=None)
    following = min((d for d in dates if d > as_of), default=None)

    # If as_of precedes the first generated schedule date, extend backwards.
    if previous is None:
        following = min((d for d in dates if d > as_of), default=maturity_date)
        previous = following - relativedelta(months=months)

    if following is None:
        return 0.0, previous, None
    elapsed = year_fraction(previous, as_of, day_count_convention)
    period = year_fraction(previous, following, day_count_convention)
    if period <= 0:
        return 0.0, previous, following
    coupon = face_value * coupon_rate / frequency
    return float(coupon * min(max(elapsed / period, 0.0), 1.0)), previous, following


def dcf_price(
    face_value: float,
    coupon_rate: float,
    maturity_date: date,
    as_of: date,
    benchmark_yield: float,
    credit_spread: float,
    frequency: int = 2,
    day_count_convention: str = "ACT/365F",
):
    """Dirty present value using nominal periodic compounding."""
    y = float(benchmark_yield) + float(credit_spread)
    if not (-0.99 < y < 5.0):
        raise ValueError("Discount yield is outside supported domain")
    flows = bond_cashflows(
        face_value, coupon_rate, maturity_date, as_of,
        frequency, day_count_convention,
    )
    return float(sum(
        amount / (1.0 + y / frequency) ** (t * frequency)
        for t, amount, _ in flows
    ))


def bond_price_details(
    face_value: float,
    coupon_rate: float,
    maturity_date: date,
    as_of: date,
    benchmark_yield: float,
    credit_spread: float,
    frequency: int = 2,
    day_count_convention: str = "ACT/365F",
):
    dirty = dcf_price(
        face_value, coupon_rate, maturity_date, as_of,
        benchmark_yield, credit_spread, frequency, day_count_convention,
    )
    accrued, previous, following = accrued_interest(
        face_value, coupon_rate, maturity_date, as_of,
        frequency, day_count_convention,
    )
    clean = dirty - accrued
    return {
        "dirty_price": float(dirty),
        "clean_price": float(clean),
        "accrued_interest": float(accrued),
        "previous_coupon_date": previous.isoformat() if previous else None,
        "next_coupon_date": following.isoformat() if following else None,
        "day_count_convention": day_count_convention.upper(),
        "discount_yield": float(benchmark_yield + credit_spread),
        "cashflow_schedule_assumption": "Regular coupon schedule generated backward from maturity; irregular stubs require explicit schedule data.",
    }
