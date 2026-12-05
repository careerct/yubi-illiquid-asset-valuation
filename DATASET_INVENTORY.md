# Dataset Inventory

# Dataset inventory

| Source | Rows | Columns | Notes |
|---|---:|---:|---|
| Month-end Yield of SGL Transactions in Government Dated Securities for Various Maturities.xlsx | 9567 | 33 | percent per annum converted to decimal |
| Careratings_Disclosure_-_11082026_20260916150422.xlsx | 4 | 12 | Payment disclosures only; no rating history inferred. |
| wdmlist_04122026.csv | 10629 | 13 | Coupon parsed from issue name only where a percent expression exists. |
| MW-Trade-Repository-primary-05-Dec-2026.csv | 45 | 12 | Primary issuance records, not secondary-market trades. |
| debt-05-Dec-2026.csv | 36268 | 16 | Additional uploaded debt list; kept separate pending field/date semantics validation. |

Counts reflect the uploaded files at preprocessing time; dates and column mappings are recorded below.

## Quality notes

# Data quality report

## Month-end Yield of SGL Transactions in Government Dated Securities for Various Maturities.xlsx
- Rows: 9567; columns: 33
- Missing cells after normalization: 0
- Duplicate keys/rows: 0
- Date coverage: 1996-04-01 to 2026-11-01

## Careratings_Disclosure_-_11082026_20260916150422.xlsx
- Rows: 4; columns: 12
- Missing cells after normalization: 18
- Duplicate keys/rows: 1
- Date coverage: 2026-08-08 to 2026-08-09
- Note: Payment disclosures only; no rating history inferred.

## wdmlist_04122026.csv
- Rows: 10629; columns: 13
- Missing cells after normalization: 15455
- Duplicate keys/rows: 0
- Date coverage: 2026-12-07 to 2077-07-06
- Note: Coupon parsed from issue name only where a percent expression exists.

## MW-Trade-Repository-primary-05-Dec-2026.csv
- Rows: 45; columns: 12
- Missing cells after normalization: 52
- Duplicate keys/rows: 0
- Date coverage: 2026-02-06 to 2026-11-13
- Note: Primary issuance records, not secondary-market trades.

## debt-05-Dec-2026.csv
- Rows: 36268; columns: 16
- Missing cells after normalization: 94421
- Duplicate keys/rows: 4734
- Date coverage: not available to not available
- Note: Additional uploaded debt list; kept separate pending field/date semantics validation.


## Source semantics
- RBI SGL workbook: monthly benchmark yield curve by integer maturity years.
- NSE WDM: bond/security master with last-traded-price snapshot and last-traded date.
- Debt list: additional bond metadata and rating text; ambiguous multi-agency ratings are not force-normalized.
- Primary issuance repository: primary issuance records only; not used as secondary trade price labels.
- CARE disclosure workbook: payment disclosures only; not treated as rating history.

The raw files under `data/raw/` are preserved. Normalized outputs under `data/processed/` are derived artifacts and can be regenerated with `python scripts/integrate_uploaded_datasets.py`.
