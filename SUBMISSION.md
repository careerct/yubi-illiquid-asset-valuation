# Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration

**Candidate Name:** Dinesh Kumar S  
**Institution & Roll Identifier:** Madras Institute of Technology | 2023503704  
**GitHub Repository:** https://github.com/careerct/yubi-illiquid-asset-valuation 
**Target Commit Hash:** f9520c63123255af5a7343d841f2167256cbf92b

## 1. Problem Definition

Illiquid fixed-income instruments have infrequent transactions and potentially stale prices. Their last traded prices may not represent current fair value. This project develops an inference engine combining financial valuation, machine-learning evaluation and statistically calibrated prediction intervals to estimate bond values and communicate uncertainty.

## 2. Solution Approach with Use Case

1. Users explore available bond observations through the dashboard.
2. Users upload datasets for validation and preprocessing.
3. The pipeline validates financial fields, dates, duplicates and source labels, and flags price outliers.
4. Engineered features describe maturity, price-to-face ratio and liquidity.
5. The valuation workflow produces discounted cash-flow estimates and model-based predictions.
6. Chronological data partitions support model training, calibration and independent testing.
7. Split-conformal prediction generates 80%, 90% and 95% prediction intervals.
8. Users inspect valuation history, model metrics, data quality and analytics.

Source provenance is retained so synthetic observations are not presented as real market transactions. Model selection uses calibration MAE, keeping test data separate from model selection.

## 3. User Interface Design

The React dashboard provides bond valuation, bond exploration, dataset management, model training and calibration, uncertainty analysis, valuation history and dashboard analytics. The FastAPI backend exposes interactive Swagger documentation.

## 4. System Architecture & Technical Approach

**Stack:** React, Vite, Python, FastAPI, Pandas, NumPy, Scikit-learn, SQLAlchemy, PostgreSQL, Docker Compose and Pytest.

**Valuation:** Discounted cash flow estimates present value from future coupon and principal payments:

\[
P=\sum_{t=1}^{n}\frac{CF_t}{(1+r_t)^t}
\]

**Model evaluation:** Linear Regression, Random Forest and Gradient Boosting are compared with a DCF baseline. Data is chronologically partitioned into 65% training, 17% calibration and 18% testing.

**Uncertainty:** Normalized split-conformal prediction uses absolute residuals scaled by face value. Finite-sample quantile handling supports conservative infinite bounds when the required rank exceeds the calibration sample.

## 5. Invariants, Concurrency & Edge Conditions

Automated tests cover invalid bond inputs, unsupported frequencies, invalid yield domains, uncertainty interval containment and nesting, empty calibration data, credit-spread price direction, deterministic synthetic generation and model training, chronological leakage prevention, and exclusion of target/date fields from model features.

Preprocessing rejects invalid financial rows, identifies duplicates, flags outliers without removing them, and leaves missing trade age as UNKNOWN. Production concurrency guarantees have not been established.

## 6. Empirical Benchmarks & Performance Metrics

**Evaluation dataset:** 600 synthetic observations: 390 training, 101 calibration and 109 test observations. Test period: 2 August–4 December 2026. Selected estimator: DCF baseline.

| Model | Calibration MAE (₹) | Test MAE (₹) | Test RMSE (₹) | R² |
|---|---:|---:|---:|---:|
| Linear Regression | 4,815.97 | 5,010.54 | 6,978.70 | 0.98068 |
| Random Forest | 1,688.60 | 2,114.41 | 3,834.57 | 0.99417 |
| Gradient Boosting | 2,150.82 | 2,995.10 | 5,057.91 | 0.98985 |
| **DCF baseline** | **383.45** | **695.41** | **1,485.12** | **0.99913** |

**Conformal test coverage:**

| Nominal | Empirical | Mean interval width (₹) |
|---|---:|---:|
| 80% | 75.23% | 1,806.48 |
| 90% | 90.83% | 2,932.93 |
| 95% | 95.41% | 4,733.20 |

**Per-row ML inference latency:** Linear Regression 0.0516 ms; Random Forest 0.3183 ms; Gradient Boosting 0.0974 ms.

The recorded metrics output did not retain benchmark host hardware or OS parameters. These are synthetic-data results, not evidence of real-market accuracy. Per-row latency is not concurrent API throughput.

**Testing and deployment:** 30/30 Pytest tests passed. Docker health verification reported backend OK, database connected and model available; frontend returned HTTP 200.

## 7. Trade-Off Analysis & Scalability Limits

The DCF baseline was selected because it achieved lower calibration and test errors than the ML candidates on this synthetic dataset. The system favors transparent financial calculations and explicit uncertainty over unverified model fusion.

Current synchronous workflows and in-memory preprocessing may become bottlenecks as data grows. Database indexing, batch valuation, background training and worker scaling are potential improvements, not yet benchmarked. Subgroup results also show that global conformal intervals do not guarantee subgroup-specific coverage.

## 8. AI Assistance Audit Log

OpenAI ChatGPT assisted with code explanations, architecture review, debugging discussions, test design and documentation. Suggestions were checked against the implementation and automated tests. The development record does not establish a specific AI-generated production defect and correction; no such incident is claimed here. Any required defect example should be added only if supported by the actual development history.