# Implementation Report

## Changes applied to the uploaded project

### Data engineering
- Canonicalized source labels (`REAL_PUBLIC`, `SYNTHETIC`, `UNKNOWN`) and fixed real/synthetic record counts.
- Added liquidity and maturity grouping without converting missing trade-age information into a false liquidity classification.
- Added a real-observation builder using the existing normalized NSE WDM, RBI yield and debt-list files.
- Benchmark matching is point-in-time safe: only RBI observations on or before the recorded last-trade date are used.
- Rating and face-value enrichment uses exact ISIN matching. Ambiguous/missing ratings remain `UNKNOWN`.
- Added a direct-file manifest collector with SHA-256, retrieval timestamp and HTML response rejection; added API/UI actions to normalize the raw source files.
- Active datasets are written to `data/processed/active_dataset.csv`.

### Financial valuation
- Added ACT/365F, ACT/360, 30/360 and ACT/ACT year fractions.
- Added regular coupon schedule handling and accrued interest.
- Added clean and dirty price outputs and coupon date metadata.
- Unified comparable screening across the comparable endpoint and valuation endpoint, including currency, known seniority, rating, maturity, coupon, sector and liquidity.
- Comparable estimates are withheld if fewer than three peers pass the threshold.

### ML and uncertainty
- Training can be restricted to a single source type. Mixed datasets require an explicit source choice.
- Every candidate model receives held-out test metrics; candidate selection still uses calibration MAE, not test performance.
- Added rating-, liquidity- and maturity-group diagnostics for error and global conformal interval coverage.
- Added median interval width.
- Added fingerprinted model artifact persistence and restore.

### API and UI
- Added dashboard analytics endpoint.
- Corrected illiquid bond count to count unique bonds with at least 90 days since last trade; unknown age is not called illiquid.
- Added bond and valuation-history pagination metadata.
- Added real-observation build and direct-file collection endpoints.
- Added day-count input, dataset build controls, dashboard distributions, subgroup calibration tables and bond filters/pagination.

## Known limitations
- The NSE price face-value basis must be verified by the operator before building observations.
- The available real data is not a complete trade tape and does not establish current fair value. A diagnostic REAL_PUBLIC model fit was technically executable, but its intervals under-covered on the diagnostic split and must not be represented as validated market performance.
- Real last-trade snapshots do not contain enough trade-history information to derive robust liquidity groups; those are left unknown.
- YTM/credit spread in the builder is an approximate regular-coupon estimate and assumes quote treatment that must be checked.
- Irregular coupon stubs, business-day calendars, ex-coupon rules and advanced redemption terms are not implemented.
- Direct public-file collection requires provider-approved direct URLs in `data/source_manifest.csv`.
- PostgreSQL/Docker and full frontend production build were not verified here.
