Submission Header: Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration

Candidate Name: Dinesh Kumar S
Institution & Roll Identifier: Madras Institute of Technology | 2023503704
GitHub Repository Link: https://github.com/careerct/yubi-illiquid-asset-valuation
Target Commit Hash: UPDATE AFTER FINAL LOCAL COMMIT

1. Problem Definition

Illiquid fixed-income instruments have sparse or stale transactions. A last-traded price may not represent current fair value. This application combines transparent valuation methods with prediction intervals and explicit source provenance.

2. Solution Approach with Use Case

The user reviews data provenance, selects or enters a bond, supplies market inputs, and requests a valuation. The backend computes a DCF estimate, screens comparable bonds, obtains an ML estimate and returns a point estimate with 80%, 90% and 95% split-conformal prediction intervals. Users can upload datasets, build historical observations from normalized NSE/RBI files, inspect model diagnostics and view valuation history.

Model training can be restricted to REAL_PUBLIC or SYNTHETIC observations; mixed datasets require an explicit source selection. The selected estimator is chosen by calibration MAE, not test-set performance. No arbitrary valuation-fusion weights are used.

3. User Interface Design

React/Vite dashboard pages cover overview, valuation, bond exploration, comparables, datasets, model diagnostics, uncertainty analysis and history. Recharts displays price, rating, liquidity and coverage distributions. FastAPI provides Swagger documentation.

4. System Architecture & Technical Approach

Stack: React, Vite, Tailwind, Recharts, Axios; FastAPI, Pydantic; Pandas, NumPy, SciPy, scikit-learn; SQLAlchemy and PostgreSQL in Docker Compose, with SQLite for local development.

DCF discounts regular coupon and principal cash flows using benchmark yield plus credit spread. Supported day counts are ACT/365F, ACT/360, 30/360 and ACT/ACT. The output distinguishes dirty price, clean price and accrued interest. Irregular stubs, business-day calendars and ex-coupon conventions are not inferred.

Comparable screening considers rating, maturity, coupon, sector, currency, seniority and liquidity; the peer estimate is withheld when fewer than three peers pass. ML candidates are Linear Regression, Random Forest and Gradient Boosting. Split conformal uses face-value-normalized absolute residuals and finite-sample rank handling.

5. Invariants, Concurrency & Edge Conditions

Input validation enforces positive face value, coupon bounds, maturity ordering and supported frequencies/day counts. Source labels are canonicalized. Missing trade age remains UNKNOWN. Outliers are flagged, not silently deleted. Benchmark observations are selected only on or before the last-trade date. Test data is excluded from fitting and calibration. Conformal rank overflow returns an infinite radius. Concurrency guarantees have not been established.

6. Empirical Benchmarks & Performance Metrics

Local benchmark: Linux x86_64, Python 3.13.5, 5 logical CPUs; 600 synthetic observations (390 train / 101 calibration / 109 test). Selected model: DCF baseline. Test MAE ₹695.41; RMSE ₹1,485.12; R² 0.999125. Empirical coverage: 80% nominal → 75.23%; 90% → 90.83%; 95% → 95.41%. For 250 in-process calls, p50/p95/p99 were 1.247/1.567/2.420 ms. These are synthetic/local results, not real-market accuracy or concurrent API throughput.

7. Trade-Off Analysis & Scalability Limits

The application favors explainable valuation and a compact service. At higher scale, profile database scans, in-memory preprocessing/training and synchronous inference. Potential remedies include indexed queries, batched valuation, background training and worker scaling; these have not been benchmarked.

8. AI Assistance Audit Log

OpenAI ChatGPT assisted with code drafting, architecture review and test design. An earlier generated database-seeding change passed Pandas Timestamp values into SQLAlchemy string columns; diagnosis identified a boundary-type mismatch and dates were converted to ISO strings before persistence. A conformal test expectation was also corrected against the finite-sample rank formula. Changes were reviewed with automated tests. Docker/PostgreSQL deployment and Vite production build remain unverified in this environment.
