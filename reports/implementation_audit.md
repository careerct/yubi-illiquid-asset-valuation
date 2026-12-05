# Implementation audit

Audit basis: source inspection of the uploaded application archive and local test execution in this environment. Status labels reflect observed code and verification, not a claim that every feature is production-ready.

## Summary
- COMPLETE (verified locally): core DCF cash-flow/price functions; split-conformal residual quantile and interval implementation; preprocessing core validation; existing pytest suite.
- PARTIAL: ML candidate training and chronological evaluation; comparable-bond screening; API routes and React dashboard; SQLAlchemy persistence and Alembic migration; synthetic example workflow; Docker configuration.
- MISSING / PARTIAL: robust adapters for the newly uploaded real datasets were absent from the existing app. Added explicit ingestion/integration script and canonical processed exports in this update.
- NOT VERIFIED: PostgreSQL service startup/migrations, Docker Compose end-to-end, frontend production build, and full browser workflow. These require services/tooling not exercised in this run.

## Existing implementation observations
- DCF uses ACT/365 time-to-payment and nominal periodic compounding; it is documented as a simplified dirty-PV approximation. Accrued-interest clean-price conversion and exchange-specific day-count conventions are not implemented.
- Conformal calibration uses the finite-sample rank and returns an infinite radius when the rank exceeds calibration sample size. It documents exchangeability and distribution-shift limitations.
- Existing preprocessing flags price/face outliers rather than deleting them. It currently applies a small generic schema and does not itself implement every requested dataset-specific mapping.
- The API contains SQLAlchemy persistence and data/model/valuation route modules. Full endpoint-by-endpoint runtime behavior and concurrent database behavior were not verified here.
- The frontend source is present; all interactive controls and visual states require browser-level verification beyond the pytest suite.
- The uploaded archive contained a Python virtual environment, caches, and a local database. These are excluded from the distributable archive; the project source, lockfiles, migrations, tests, docs, data, and reports are retained. The uploaded `.env` is excluded to avoid packaging local secrets/configuration.

## Dataset integration added
- `scripts/integrate_uploaded_datasets.py` performs explicit source-specific normalization for the five uploaded datasets (four required plus the additional debt list).
- Raw uploads are retained unmodified under `data/raw/`; processed outputs are in `data/processed/`.
- Every processed record carries source type, source name, and original filename. The primary-market file is explicitly marked `PRIMARY_ISSUANCE`; it is not represented as secondary trading.
- CARE payment disclosures are not converted into a rating history. No unsupported issuer joins or yield interpolation are performed.
- Detailed inventory, quality, and mapping reports are generated under `reports/`.

## Verification
- Existing automated tests: 16 passed in 2.20 seconds in the provided Python environment.
- Dataset integration script: completed successfully and generated outputs/reports.
- Not run: PostgreSQL, Docker Compose, frontend build, browser interaction, end-to-end sample valuation on imported real data, memory/concurrency benchmarks.
