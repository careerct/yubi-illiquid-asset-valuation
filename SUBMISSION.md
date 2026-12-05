Submission Header: Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration

Candidate Name: Dinesh Kumar S
Institution & Roll Identifier: Madras Institute of Technology | 2023503704
GitHub Repository Link: https://github.com/careerct/yubi-illiquid-asset-valuation
Target Commit Hash: 7746a496a554538267dd4596b937ac8491c683e4

1. Problem Definition

Illiquid fixed-income instruments may have sparse, stale or infrequent secondary-market trades. A last-traded price may not represent current fair value. This system estimates a reference bond value and reports uncertainty intervals, while preserving data provenance and limitations.

2. Solution Approach with use case
User reviews dataset quality and provenance.
User selects or enters bond terms plus benchmark yield and credit spread.
Backend validates inputs and computes the DCF reference value.
Comparable bonds are screened; the peer estimate is withheld if fewer than three pass.
Linear Regression, Random Forest, Gradient Boosting and the DCF baseline are compared on calibration MAE; the lowest-error eligible candidate is selected.
A point estimate returns with 80%, 90% and 95% intervals. Users can also upload CSV/Excel/JSON data and inspect diagnostics and history.

Trade-off: selecting one model on calibration MAE, instead of weighted blending, keeps results explainable and avoids arbitrary weights, but ignores complementary model strengths. Split conformal needs no distributional assumption, but relies on exchangeability.

3. User Interface Design

A React/Vite dashboard provides overview metrics, bond valuation inputs, dataset upload and provenance, model/calibration diagnostics, charts and valuation history. FastAPI exposes OpenAPI documentation at /docs. Full browser workflow verification remains outstanding.

4. System Architecture & Technical Approach

Stack: React, Vite, Tailwind CSS, Recharts, Axios; FastAPI, Pydantic; Pandas, NumPy, SciPy, scikit-learn; SQLAlchemy; PostgreSQL in Docker Compose and SQLite locally.

Valuation: coupon and principal cash flows are discounted at benchmark_yield + credit_spread, using nominal periodic compounding and ACT/365 time-to-payment. This is a simplified dirty-present-value approximation. Comparable screening uses rating, maturity, coupon and sector similarity.

Uncertainty: observations are chronologically split into 65% training, 17% calibration and the remainder held-out test data. Absolute calibration residuals are normalized by face value. For miscoverage α, the conformal rank is ceil((n_cal + 1) × (1 − α)). If this rank exceeds the calibration sample count, the radius is infinite.

Data: uploaded public files are preserved under data/raw/ and normalized by a source-specific script. Inventory reports 9,567 government-security yield rows, 4 CARE payment-disclosure rows, 10,629 NSE WDM rows, 45 primary-issuance rows and 36,268 additional debt-list rows. Primary issuance is not treated as secondary trading; CARE payment disclosures are not treated as rating histories. Synthetic demo data is explicitly labelled and is not real-market evidence.

5. Invariants, Concurrency & Edge Conditions

The implementation validates positive face value, maturity ordering, supported payment frequencies, finite calibration values and valid conformal α. Calibration and test partitions remain separate from model fitting. Source provenance is retained; missing source labels are not assumed to represent real trades. Conformal rank overflow returns an infinite interval. Tests cover invalid bond inputs, unsupported frequency, out-of-domain discount yield, invalid calibration data and interval containment.

The supplied test report records 16 passing tests. Concurrent API/database behavior has not been verified, so no concurrency guarantee is claimed.

6. Empirical Benchmarks & Performance Metrics

Recorded environment: Linux x86_64, Python 3.13.5, 3 logical CPUs. Dataset: 600 synthetic observations (390 train / 101 calibration / 109 test). Selected candidate: DCF baseline.

Test MAE: ₹695.41; RMSE: ₹1,485.12; R²: 0.9991.
Empirical coverage: 80% nominal → 75.23%; 90% → 90.83%; 95% → 95.41%.
250 in-process predictions: p50 1.087 ms; p95 1.677 ms; p99 2.854 ms. These are synthetic-data and local in-process results, not real-market accuracy or concurrent API throughput. R² is affected by face-value scale variation. Memory and CPU utilization were not measured.
7. Trade-Off Analysis & Scalability Limits

The prototype favors transparent valuation and a compact service over distributed infrastructure. At 10× scale, likely bottlenecks are in-memory training, full-frame preprocessing, historical scans and synchronous requests. Proposed remedies after profiling include indexed PostgreSQL queries, vectorized/batched valuation, background training jobs, connection pooling, caching and horizontal API workers. These improvements have not been benchmarked.

8. AI Assistance Audit Log (Mandatory)

OpenAI ChatGPT (GPT-6) assisted with architecture discussion, code drafting, test design and documentation. Generated database-seeding code once passed Pandas Timestamp values into SQLAlchemy string columns, causing SQLite startup failure. The issue was diagnosed as a boundary-type mismatch and fixed by converting dates to ISO-8601 strings before persistence; the FastAPI integration test then passed. A conformal-test expectation was also checked against the finite-sample rank formula and corrected. Generated code and claims were reviewed against tests and project behavior. Verification boundary: the supplied audit records 16 passing tests and successful dataset integration. PostgreSQL startup/migrations, Docker Compose end-to-end execution, frontend production build, full browser workflow and valuation on imported real data were not verified. Do not claim these as completed until they pass on the final submission checkout.