# Project Audit – Yubi Problem Statement 2

Audit basis: uploaded source ZIP, official Yubi assignment and Master Development Prompt. Status reflects code changes in this workspace and the checks actually run here.

| Requirement | Existing implementation / current result | Status | Remaining limitation |
|---|---|---|---|
| Preserve original datasets | Raw RBI, NSE WDM, CARE disclosure, primary issuance and debt-list files retained | Completed | Data source terms and quote semantics still require human verification |
| Normalize source labels | Centralized REAL_PUBLIC/SYNTHETIC aliases and report counts | Completed | Unknown/user-supplied labels remain distinct by design |
| Unified real observation builder | New NSE last-trade + prior RBI curve builder; exact-ISIN debt-list enrichment | Partially completed | Requires verified NSE price face-value basis; output is historical last-trade snapshots, not current marks or a complete trade tape |
| Automated public data collection | Direct-file manifest downloader with URL, timestamp, SHA-256 and HTML rejection | Partially completed | Provider-specific portal exports may remain manual; no undocumented endpoint scraping |
| Preprocessing | Schema validation, dates/numerics, duplicate removal, source counts, outlier flags, missing-value and liquidity/maturity groups | Completed | Legacy uploads without frequency default to semiannual and are flagged in assumptions |
| Synthetic generation | Existing deterministic generator retained | Completed | Synthetic performance is not real-market evidence |
| DCF | Regular coupon schedules, ACT/365F, ACT/360, 30/360, ACT/ACT, clean/dirty and accrued interest | Partially completed | Irregular stubs, business-day calendars, ex-coupon and instrument-specific options are not modeled |
| Comparable valuation | Shared scoring, currency and known-seniority screening, peer threshold and minimum of three | Completed | Quality depends on observed comparable coverage and metadata |
| ML models | Linear Regression, Random Forest, Gradient Boosting; calibration selection and independent test metrics per model | Completed | Real-data quality and sample sufficiency determine usefulness |
| Group evaluation | Rating, liquidity and maturity group MAE/RMSE/R² and global-interval coverage diagnostics | Completed | Global conformal radius only; not group-conditional guarantees; small groups flagged |
| Split conformal | Existing finite-sample rank logic retained; normalized by face value; 80/90/95 levels | Completed | Exchangeability/time-dependence limitations remain |
| API | Data build, direct-file collection, analytics, source-specific training, pagination, valuation details | Partially completed | Some response payloads remain dictionaries rather than explicit Pydantic response models |
| Persistence | Active CSV and fingerprinted joblib model artifact restored on restart; Docker volumes added | Completed in local implementation | PostgreSQL/Docker persistence not exercised in this environment |
| PostgreSQL | SQLAlchemy models and Alembic initial migration retained | Needs verification | Live PostgreSQL migration and relational integrity verification not run; some model relationships still use indexed identifiers rather than foreign keys |
| React dashboard | Price/rating/liquidity/coverage charts, subgroup tables, day-count input, real-data builder, filters and pagination | Implemented; build needs verification | npm dependency install/build blocked by unavailable registry package cache/network |
| Automated tests | 23 tests pass | Completed for Python test suite | Does not prove live PostgreSQL, Docker or browser execution |
| Docker Compose | Compose configuration and persistent volumes updated | Needs verification | Docker executable unavailable in this execution environment |
| Benchmarks | 250 in-process predictions and subgroup evaluation generated | Completed for local synthetic benchmark | Not concurrent API throughput; not real-market performance |

## Critical data interpretation

The NSE source bundled in the project is a security-master last-traded-price snapshot. It is not a complete historical secondary-market trade tape. The real observation builder therefore requires the operator to confirm the quoted face-value basis, aligns the RBI benchmark only to a date on or before the last trade, and labels the output as historical last-trade observations. It does not treat the uploaded primary issuance file as secondary trading or CARE payment disclosures as rating histories.

A diagnostic run with a hypothetical basis of 100 produced 2,513 candidate rows and exercised source-specific model fitting. Its 80% and 90% test coverage materially under-covered; this is not an approved dataset or verified price-unit assumption. The generated file was removed after the diagnostic.
