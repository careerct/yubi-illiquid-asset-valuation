# Submission Header: Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration

**Candidate Name:** [Candidate Full Name]  
**Institution & Roll Identifier:** [College Name | Roll Number]  
**GitHub Repository Link:** [Public Repository URL]  
**Target Commit Hash:** [Exact 7-to-40 character SHA]

## 1. Problem Definition
Estimate current fair values for non-actively traded fixed-income instruments when recent transactions are sparse or stale. Return a point estimate with statistically interpretable prediction intervals and explicit limitations.

## 2. Solution Approach with usecase
The user enters bond terms, market benchmark yield, credit spread and last-trade age. The engine computes a discounted-cash-flow baseline, searches for comparable instruments, evaluates ML candidates, selects the best candidate on a chronological calibration partition, and returns 80%, 90% and 95% split-conformal prediction intervals. The initial bundled observations are reproducible synthetic examples, never represented as market transactions. Public Indian sources are inventoried for authorized import.

## 3. User Interface Design
A React dashboard provides overview metrics, bond valuation form, dataset upload and provenance, model/calibration diagnostics and valuation history. Charts are driven by backend responses; empty, loading and API error states are handled.

## 4. System Architecture & Technical Approach
React/Vite communicates with FastAPI/Pydantic. Pandas and NumPy handle ingestion and features; SciPy/scikit-learn support statistical and ML workflows. SQLAlchemy persists bonds, transactions and valuations in PostgreSQL (SQLite local mode). DCF discounts coupons and principal at benchmark plus credit spread. ML candidates are Linear Regression, Random Forest and Gradient Boosting. Model selection compares calibration MAE with a DCF baseline. Split conformal uses sorted absolute calibration residuals and finite-sample rank `ceil((n+1)(1−α))`.

## 5. Invariants, Concurrency & Edge Conditions
Reject invalid maturities, nonpositive face values/prices, unsupported frequencies and missing required values. Do not silently zero-fill financial inputs. Keep source type labels, chronological partitions and calibration/test separation. Reject invalid α and use an infinite radius when the finite-sample rank exceeds calibration size. Persist model/calibration version context. Tests cover formula, data, interval, API and edge invariants.

## 6. Empirical Benchmarks & Performance Metrics
Executed in this build environment: Linux x86_64, Python 3.13.5, 3 logical CPUs; 600 synthetic rows (390 train / 101 calibration / 109 test). Selected DCF baseline: calibration MAE ₹383.45; held-out test MAE ₹695.41, RMSE ₹1,485.12, R² 0.9991. Test empirical coverage: 80% nominal → 75.23%; 90% → 90.83%; 95% → 95.41%. For 250 in-process predictions, p50/p95/p99 were 1.087/1.677/2.854 ms. These are synthetic-only results; R² is affected by face-value scale variation. API concurrency, memory and real-market performance were not measured.

## 7. Trade-Off Analysis & Scalability Limits
The prototype favors a compact synchronous API and transparent DCF/comparable methods over distributed infrastructure. At 10× scale, likely bottlenecks are in-memory training, full-frame preprocessing and unindexed historical scans. Remedies: indexed PostgreSQL filters, vectorized/batched valuation, background model jobs, connection pooling and horizontal API replicas after profiling.

## 8. AI Assistance Audit Log (Mandatory)
AI assistance used: OpenAI ChatGPT (GPT-6) for architecture, code drafting, test design and documentation. During integration, generated database-seeding code passed Pandas `Timestamp` objects into SQLAlchemy string columns; SQLite rejected the values at startup. The diagnosis was a boundary-type mismatch, not a database schema issue. The correction explicitly converts maturity, issue and observation dates to ISO-8601 strings before persistence. The FastAPI integration test then passed. A test expectation for the conformal order statistic was also corrected after checking the specified finite-sample rank `ceil((n+1)(1−α))`; the implementation itself was retained and tested. Verify with `pytest -q` on the final checkout.
