# Architecture

```text
React + Recharts + Axios
        |
      FastAPI
        |
  +-----+------------------+
  |         |              |
Ingestion  Valuation    Evaluation
  |       DCF / peers / ML   |
  |         |              |
Preprocessing -> Split conformal calibration
        |
SQLAlchemy -> PostgreSQL (SQLite local mode)
```

Model data is chronologically partitioned into train, calibration and test segments. Calibration residuals are never used to fit the estimator; test observations do not set conformal quantiles. The default data is synthetic and is used only to exercise the software workflow.
