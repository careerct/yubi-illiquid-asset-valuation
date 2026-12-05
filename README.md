# Yubi – Illiquid Asset Valuation & Uncertainty Calibration

A working reference application for Problem Statement 2. It combines a transparent discounted-cash-flow (DCF) baseline, comparable-bond analysis, supervised ML candidates, chronological model selection, and split-conformal prediction intervals. The default dataset is explicitly synthetic and is **not** a record of actual market trades.

## 1. Architecture

- **React + Vite + Tailwind + Recharts + Axios**: responsive valuation dashboard.
- **FastAPI + Pydantic**: data, model, valuation and calibration APIs (`/docs`).
- **Pandas / NumPy / SciPy / scikit-learn**: preprocessing, financial features and model comparison.
- **SQLAlchemy + PostgreSQL**: durable bond, transaction and valuation tables. SQLite is the local quick-start default.
- **Pytest**: formula, calibration, edge-case, invariant and API tests.

Request flow: React → FastAPI validation → DCF / comparable / selected ML candidate → split-conformal interval → PostgreSQL persistence → API response.

## 2. Financial methodology

The DCF engine discounts contractual coupon and principal cash flows using benchmark yield plus credit spread. It supports annual, semiannual, quarterly and monthly frequencies. The implemented schedule uses ACT/365 time-to-payment and nominal periodic compounding; this is a documented simplified convention, not a full exchange-specific day-count engine. The displayed DCF is a dirty present value approximation; accrued-interest clean-price conversion is not currently implemented.

Comparable bonds are ranked using rating, time-to-maturity, coupon and sector similarity. A comparable estimate is withheld unless at least three peers satisfy the rating and maturity filter.

Linear Regression, Random Forest and Gradient Boosting are trained on the training partition. The best ML candidate is selected by calibration MAE and compared with the DCF baseline; the final selected candidate is whichever has lower calibration MAE. The test partition is held out for final metrics. No arbitrary fusion weights are used.

Split conformal uses absolute residuals normalized by face value normalized by face value on a separate calibration partition. For miscoverage α, rank `k = ceil((n_cal + 1) × (1 − α))`; when `k > n_cal`, the radius is infinite (conservative finite-sample handling). Nominal 80%, 90% and 95% intervals are supported. Standard split-conformal marginal coverage relies on exchangeability; temporal dependence, regime shifts and synthetic-only data limit real-market interpretation.

## 3. Data sources and provenance

The source catalogue is documented in `reports/dataset_inventory.md`. Investigated public portals include:

- NSE debt reports and corporate-bond archives: https://www.nseindia.com/all-reports-debt
- SEBI corporate-bond archives: https://www.sebi.gov.in/debt/corpbondsarchives.html
- RBI DBIE: https://data.rbi.org.in/DBIE/
- BSE debt market: https://www.bseindia.com/markets/debt/debt_search.aspx

These are catalogued public sources; this repository does not claim that external files were downloaded. Export legally accessible CSV/Excel/JSON files from the source portal and upload them through Dataset Management. Required columns: `bond_id, face_value, coupon_rate, maturity_date, rating, price, as_of_date`. Preserve a `source_type` column (`real` or `synthetic`) and original source metadata. Do not combine synthetic observations with real market trades in reported real-world metrics.

Generate reproducible sample data:

```powershell
python scripts/generate_synthetic_data.py 600
python scripts/preprocess_data.py
```

## 4. Quick start – Windows (local)

Prerequisites: Python 3.12 recommended (3.11+), Node.js 20+ and npm. PostgreSQL is optional for local quick start; SQLite is used by default. Docker Desktop is an alternative.

```powershell
# From the extracted project folder
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open a second PowerShell terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. Backend: http://127.0.0.1:8000. Swagger: http://127.0.0.1:8000/docs. Health: http://127.0.0.1:8000/api/health.

The first backend start generates a deterministic 600-row synthetic sample, preprocesses it, chronologically trains the candidate models, calibrates the selected predictor, creates local tables and inserts synthetic sample bonds/transactions. This keeps the demo self-contained; startup duration depends on the machine.

## 5. Docker one-command execution

With Docker Desktop running, from the project root:

```powershell
docker compose up --build
```

Frontend: http://localhost:8080. API: http://localhost:8000/docs. Stop with `Ctrl+C`, then `docker compose down`. To remove local PostgreSQL data too: `docker compose down -v` (destructive).

## 6. API overview

- `GET /api/health`, `/api/config`, `/api/dashboard/summary`
- `GET /api/data/summary`, `/api/data/inventory`, `/api/data/quality-report`
- `POST /api/data/upload`, `/api/data/collect`, `/api/data/generate-synthetic`, `/api/data/preprocess`
- `GET /api/bonds`, `/api/bonds/{bond_id}`, `/api/bonds/{bond_id}/comparables`; `POST /api/bonds`
- `POST /api/models/train`, `GET /api/models`, `/api/models/metrics`
- `POST /api/valuation/predict`, `/api/valuation/batch`, `GET /api/valuation/history`, `/api/valuation/{id}`
- `POST /api/uncertainty/calibrate`, `/api/uncertainty/predict`, `GET /api/uncertainty/metrics`
- `POST /api/evaluation/run`, `GET /api/evaluation/results`

Interactive OpenAPI documentation is available at `/docs`.

## 7. Testing and benchmarks

```powershell
pytest -q
python scripts/run_benchmarks.py
```

Benchmark output records local in-process prediction latency percentiles and model metrics in `reports/benchmark_report.json`. It is not a concurrent API throughput benchmark. Run the commands on the target evaluation machine and retain the generated results. Do not present synthetic-only performance as empirical real-market accuracy.

## 8. PostgreSQL configuration

For Docker, Compose provisions PostgreSQL and sets `DATABASE_URL`. For local PostgreSQL, create a database and set (in `.env`):

```env
DATABASE_URL=postgresql+psycopg://YOUR_USER:YOUR_PASSWORD@localhost:5432/yubi
```

Never commit `.env` or credentials. SQLAlchemy tables are initialized on application startup; Alembic environment is included for migration authoring.

## 9. Troubleshooting

- **Python command missing:** install Python 3.12 and enable PATH; use `py -3.12`.
- **PowerShell activation blocked:** run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.
- **npm missing:** install Node.js LTS, reopen terminal, verify `node --version` and `npm --version`.
- **Port 8000 / 5173 busy:** stop the conflicting process or change Uvicorn/Vite ports and proxy accordingly.
- **API unavailable in UI:** keep backend terminal running; test `/api/health`.
- **PostgreSQL connection error:** verify host, port, database, credentials and that PostgreSQL is ready; local default SQLite avoids this requirement.
- **CSV upload rejected:** verify required columns, date formats and positive price/face value; missing finance values are rejected, not zero-filled.
- **Docker failure:** ensure Docker Desktop is running; inspect `docker compose logs -f backend db frontend`.

## 10. Limitations / next engineering increments

The sample collector records source URLs and access caveats; it does not automate restricted downloads. External NSE/SEBI/RBI files require source-specific adapters and schema verification. Current DCF is a simplified schedule and does not yet implement all Indian market day-count conventions, irregular stubs, accrued-interest clean pricing, calls/puts or amortization. Comparable matching is a transparent prototype score. Conformal coverage on dependent market time series is not guaranteed. Benchmark throughput under concurrent load and real-market out-of-sample calibration remain to be measured with authorized real data.

### Frontend lockfile note

Direct frontend dependencies are exact-version pinned in `frontend/package.json`. This build environment could not access the npm registry, so it could not generate `frontend/package-lock.json` or run a Vite production build. Run `npm install` once in `frontend/` on a network-enabled machine, commit the generated lockfile, then use `npm ci` for reproducible installs. See `docs/dependency-lock-status.md`.

## Submission freeze reminder

The official guidelines state a Sunday 5:00 PM IST hard cutoff. Confirm the applicable calendar date with your campus coordinator. Submit the exact Git commit SHA created at or before the cutoff and do not push further commits to the submitted branch after the deadline.


## Uploaded dataset integration

The source files supplied with this project are preserved under `data/raw/` and normalized by `scripts/integrate_uploaded_datasets.py`. Run from the repository root:

```bash
python scripts/integrate_uploaded_datasets.py
```

The script writes `market_rates.csv`, `credit_disclosures.csv`, `bond_master.csv`, `primary_issuance.csv`, and `debt_list.csv` under `data/processed/`, plus inventory, quality, and integration reports. The yield workbook reports yields in percent per annum; the processed file preserves that field and adds a decimal-rate field. CARE data is payment-disclosure data, not a complete rating history. The primary issuance repository is explicitly labelled `PRIMARY_ISSUANCE` and is not secondary-market trade data. No unsupported joins or interpolated yield observations are created.

`source_type=REAL_PUBLIC`, source name, and original filename are retained for provenance. The extra debt-list CSV is treated as an additional separate source. See `reports/implementation_audit.md` for the verification boundary and `reports/dataset_integration_report.md` for source-specific mappings.
