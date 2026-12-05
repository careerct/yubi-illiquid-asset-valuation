# Test and Verification Report

## Python tests
Command: `python -m pytest -q`

Result: **24 passed**.

The original 16-test suite passed before enhancements. Eight additional tests cover:
- REAL_PUBLIC/SYNTHETIC source alias normalization and counts.
- Unknown trade-age handling.
- Clean/dirty price identity.
- ACT/365F, ACT/360, 30/360 and ACT/ACT year fractions.
- Minimum comparable peer enforcement.
- Approximate YTM par-bond sanity and conservative rating normalization.
- Model test metrics and coverage diagnostics by rating, liquidity and maturity.
- API dashboard analytics, bond pagination headers and clean/dirty valuation response.

## API smoke checks
Using FastAPI TestClient with the local SQLite configuration:
- `/api/health` – 200
- `/api/dashboard/summary` – 200
- `/api/dashboard/analytics` – 200
- `/api/data/summary` – 200
- `/api/bonds?limit=5&offset=0` – 200
- `/api/models/metrics` – 200
- `/api/uncertainty/metrics` – 200
- `/api/valuation/predict` with ACT/360 – 200
- `/api/data/integrate-sources` – 200; all five normalized source inventory entries returned

The real-observation build endpoint was also exercised with a diagnostic face-value basis of 100, yielding 2,513 candidate historical observations. A source-specific REAL_PUBLIC model fit was also exercised on those candidate rows (1,633 train / 427 calibration / 453 test). The 80% and 90% observed coverages were materially below nominal. This is not a valid market result: the quote basis was not verified from NSE documentation, liquidity history is unavailable, and the YTM/price semantics remain approximate. The generated active dataset and report were deleted after the diagnostic.

## Frontend syntax
The React JSX source was transpiled with the installed TypeScript JSX transpiler: zero syntax diagnostics.

## Not verified in this environment
- `npm ci` / Vite production build: unavailable package tarball (`yaml-2.9.1.tgz`) was not in the offline npm cache; the online install attempt was interrupted by the environment execution limit.
- Docker Compose / container startup: Docker executable access returned PermissionError.
- Live PostgreSQL startup and Alembic migration: no Docker/PostgreSQL service available.
- Full browser interaction / visual regression.
- Concurrent API throughput and load testing.

Do not interpret the unverified items as passed.

The final suite also checks chronological year-wise model diagnostics. The latest run completed with 24 passing tests.
