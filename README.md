# Yubi – Illiquid Asset Valuation & Uncertainty Calibration

A working reference application for **Problem Statement 2**. It combines a transparent discounted-cash-flow (DCF) baseline, comparable-bond analysis, supervised machine-learning candidates, chronological model selection, and split-conformal prediction intervals.

> **Dataset note:** The default dataset is explicitly synthetic and is not a record of actual market trades.

---

## 1. Architecture

### Technology Stack

| Component | Technologies | Purpose |
|---|---|---|
| Frontend | React, Vite, Tailwind CSS, Recharts, Axios | Responsive valuation dashboard |
| Backend | FastAPI, Pydantic | Data, model, valuation and calibration APIs |
| Data Processing | Pandas, NumPy, SciPy | Preprocessing and financial features |
| Machine Learning | Scikit-learn | Model training and comparison |
| Database | SQLAlchemy, PostgreSQL | Durable bond, transaction and valuation tables |
| Local Database | SQLite | Local quick-start default |
| Testing | Pytest | Formula, calibration, edge-case, invariant and API tests |

### Request Flow

```text
React Frontend
      |
      v
FastAPI Validation
      |
      v
DCF / Comparable / Selected ML Candidate
      |
      v
Split-Conformal Prediction Interval
      |
      v
PostgreSQL Persistence
      |
      v
API Response
```

---

## 2. Financial Methodology

### 2.1 Discounted Cash Flow (DCF)

The DCF engine discounts contractual coupon and principal cash flows using:

- Benchmark yield
- Credit spread

It supports annual, semiannual, quarterly and monthly payment frequencies.

**Implementation details:**
- Uses ACT/365 time-to-payment.
- Uses nominal periodic compounding.
- The implemented schedule is a simplified convention, not a full exchange-specific day-count engine.
- The displayed DCF is a dirty present-value approximation.
- Accrued-interest clean-price conversion is not currently implemented.

### 2.2 Comparable-Bond Analysis

Comparable bonds are ranked using:

- Credit-rating similarity
- Time-to-maturity similarity
- Coupon similarity
- Sector similarity

A comparable estimate is withheld unless at least three peers satisfy the rating and maturity filter.

### 2.3 Machine-Learning Model Selection

The following models are trained on the training partition:

1. Linear Regression
2. Random Forest
3. Gradient Boosting

The best ML candidate is selected using calibration MAE and compared with the DCF baseline. The final selected candidate is whichever has lower calibration MAE.

The test partition is held out for final metrics. No arbitrary fusion weights are used.

### 2.4 Split-Conformal Prediction

Split conformal prediction uses absolute residuals normalized by face value on a separate calibration partition.

For miscoverage α, the rank is:

\[
k = \lceil (n_{cal}+1)(1-\alpha) \rceil
\]

When \(k > n_{cal}\), the radius is infinite, providing conservative finite-sample handling.

Supported nominal prediction intervals:

- 80%
- 90%
- 95%

**Important:** Standard split-conformal marginal coverage relies on exchangeability. Temporal dependence, regime shifts and synthetic-only data limit real-market interpretation.

---

## 3. Data Sources and Provenance

The source catalogue is documented in `reports/dataset_inventory.md`.

Investigated public portals include:

| Source | Link |
|---|---|
| NSE Debt Reports and Corporate-Bond Archives | [NSE](https://www.nseindia.com/all-reports-debt) |
| SEBI Corporate-Bond Archives | [SEBI](https://www.sebi.gov.in/debt/corpbondsarchives.html) |
| RBI Database on Indian Economy | [RBI DBIE](https://data.rbi.org.in/DBIE/) |
| BSE Debt Market | [BSE](https://www.bseindia.com/markets/debt/debt_search.aspx) |

These are catalogued public sources; this repository does not claim that external files were downloaded.

Export legally accessible CSV, Excel or JSON files from the source portal and upload them through Dataset Management.

### Required Dataset Columns

```text
bond_id
face_value
coupon_rate
maturity_date
rating
price
as_of_date
```

Preserve a `source_type` column (`real` or `synthetic`) and original source metadata.

**Do not combine synthetic observations with real market trades in reported real-world metrics.**

### Generate Reproducible Sample Data

```powershell
python scripts/generate_synthetic_data.py 600
python scripts/preprocess_data.py
```

---

## 4. Quick Start – Windows (Local)

### Prerequisites

- Python 3.12 recommended (3.11+)
- Node.js 20+
- npm
- PostgreSQL is optional for local quick start; SQLite is used by default.
- Docker Desktop is an alternative.

### Step 1: Set Up the Backend

Run these commands from the extracted project folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt

Copy-Item .env.example .env

uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8000
```

### Step 2: Set Up the Frontend

Open a second PowerShell terminal:

```powershell
cd frontend
npm ci
npm run dev
```

### Step 3: Open the Application

| Service | URL |
|---|---|
| Frontend | [http://localhost:5173](http://localhost:5173) |
| Backend | [http://127.0.0.1:8000](http://127.0.0.1:8000) |
| Swagger API Documentation | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |
| Health Check | [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health) |

### First Backend Startup

The first backend start:

1. Generates a deterministic 600-row synthetic sample.
2. Preprocesses the sample.
3. Chronologically trains the candidate models.
4. Calibrates the selected predictor.
5. Creates local database tables.
6. Inserts synthetic sample bonds and transactions.

This keeps the demo self-contained. Startup duration depends on the machine.

---

## 5. Docker – One-Command Execution

With Docker Desktop running, execute this command from the project root:

```powershell
docker compose up --build
```

### Application URLs

| Service | URL |
|---|---|
| Frontend | [http://localhost:8080](http://localhost:8080) |
| API Documentation | [http://localhost:8000/docs](http://localhost:8000/docs) |

### Stop the Application

Press `Ctrl + C`, then run:

```powershell
docker compose down
```

To remove local PostgreSQL data as well:

```powershell
docker compose down -v
```

> **Warning:** The `-v` option is destructive and removes the associated database volume.

---

## 6. API Overview

### Health and Dashboard

| Method | Endpoint |
|---|---|
| GET | `/api/health` |
| GET | `/api/config` |
| GET | `/api/dashboard/summary` |

### Data Management

| Method | Endpoint |
|---|---|
| GET | `/api/data/summary` |
| GET | `/api/data/inventory` |
| GET | `/api/data/quality-report` |
| POST | `/api/data/upload` |
| POST | `/api/data/collect` |
| POST | `/api/data/generate-synthetic` |
| POST | `/api/data/preprocess` |

### Bond Management

| Method | Endpoint |
|---|---|
| GET | `/api/bonds` |
| GET | `/api/bonds/{bond_id}` |
| GET | `/api/bonds/{bond_id}/comparables` |
| POST | `/api/bonds` |

### Model Management

| Method | Endpoint |
|---|---|
| POST | `/api/models/train` |
| GET | `/api/models` |
| GET | `/api/models/metrics` |

### Valuation

| Method | Endpoint |
|---|---|
| POST | `/api/valuation/predict` |
| POST | `/api/valuation/batch` |
| GET | `/api/valuation/history` |
| GET | `/api/valuation/{id}` |

### Uncertainty Calibration

| Method | Endpoint |
|---|---|
| POST | `/api/uncertainty/calibrate` |
| POST | `/api/uncertainty/predict` |
| GET | `/api/uncertainty/metrics` |

### Evaluation

| Method | Endpoint |
|---|---|
| POST | `/api/evaluation/run` |
| GET | `/api/evaluation/results` |

Interactive OpenAPI documentation is available at:

[http://localhost:8000/docs](http://localhost:8000/docs)

---

## 7. Testing and Benchmarks

Run the test suite:

```powershell
pytest -q
```

Run benchmarks:

```powershell
python scripts/run_benchmarks.py
```

Benchmark output records local in-process prediction latency percentiles and model metrics in:

```text
reports/benchmark_report.json
```

**Benchmark limitations:**
- It is not a concurrent API throughput benchmark.
- Run the commands on the target evaluation machine and retain the generated results.
- Do not present synthetic-only performance as empirical real-market accuracy.

---

## 8. PostgreSQL Configuration

For Docker, Docker Compose provisions PostgreSQL and sets `DATABASE_URL`.

For local PostgreSQL:

1. Create a database.
2. Configure the connection string in `.env`.

```env
DATABASE_URL=postgresql+psycopg://YOUR_USER:YOUR_PASSWORD@localhost:5432/yubi
```

**Security notes:**
- Never commit `.env` files.
- Never commit database credentials.
- SQLAlchemy tables are initialized on application startup.
- An Alembic environment is included for migration authoring.

---

## 9. Troubleshooting

| Problem | Solution |
|---|---|
| Python command missing | Install Python 3.12, enable PATH and use `py -3.12`. |
| PowerShell activation blocked | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again. |
| npm missing | Install Node.js LTS, reopen the terminal and verify `node --version` and `npm --version`. |
| Port 8000 or 5173 busy | Stop the conflicting process or change Uvicorn/Vite ports and proxy accordingly. |
| API unavailable in UI | Keep the backend terminal running and test `/api/health`. |
| PostgreSQL connection error | Verify host, port, database, credentials and PostgreSQL readiness. The local SQLite default avoids this requirement. |
| CSV upload rejected | Verify required columns, date formats and positive price/face value. Missing finance values are rejected, not zero-filled. |
| Docker failure | Ensure Docker Desktop is running and inspect logs using `docker compose logs -f backend db frontend`. |

---

## 10. Limitations and Next Engineering Increments

- The sample collector records source URLs and access caveats; it does not automate restricted downloads.
- External NSE, SEBI and RBI files require source-specific adapters and schema verification.
- The current DCF is a simplified schedule and does not yet implement all Indian market day-count conventions, irregular stubs, accrued-interest clean pricing, calls/puts or amortization.
- Comparable matching is a transparent prototype score.
- Conformal coverage on dependent market time series is not guaranteed.
- Benchmark throughput under concurrent load and real-market out-of-sample calibration remain to be measured with authorized real data.

---

## 11. Frontend Dependency Pinning

Direct frontend dependencies are exact-version pinned in `frontend/package.json`, and the resolved dependency tree is locked in the committed `frontend/package-lock.json`.

Always install with:

```powershell
npm ci
```

Do not use `npm install` for reproducible installation because `npm ci` respects the committed lockfile.

The frontend Dockerfile uses the same installation approach.

A frontend production build must be verified on the final checkout before it is reported as passing:

```powershell
cd frontend
npm run build
```

See `docs/dependency-lock-status.md`.

---

## 12. Uploaded Dataset Integration

The source files supplied with this project are preserved under:

```text
data/raw/
```

They are normalized using:

```text
scripts/integrate_uploaded_datasets.py
```

Run from the repository root:

```bash
python scripts/integrate_uploaded_datasets.py
```

The script writes the following files under `data/processed/`:

```text
market_rates.csv
credit_disclosures.csv
bond_master.csv
primary_issuance.csv
debt_list.csv
```

It also generates inventory, quality and integration reports.

### Dataset Handling and Provenance

- The yield workbook reports yields in percent per annum.
- The processed file preserves that field and adds a decimal-rate field.
- CARE data is payment-disclosure data, not a complete rating history.
- The primary issuance repository is explicitly labelled `PRIMARY_ISSUANCE` and is not secondary-market trade data.
- No unsupported joins or interpolated yield observations are created.
- `source_type=REAL_PUBLIC`, source name and original filename are retained for provenance.
- The extra debt-list CSV is treated as an additional separate source.

For additional details, see:

- `reports/implementation_audit.md`
- `reports/dataset_integration_report.md`

---

## 13. Submission Freeze Reminder

The official guidelines state a **Sunday 5:00 PM IST hard cutoff**. Confirm the applicable calendar date with your campus coordinator.

Submit the exact Git commit SHA created at or before the cutoff. Do not push further commits to the submitted branch after the deadline.

---

**Project:** Yubi – Illiquid Asset Valuation & Uncertainty Calibration  
**Problem Statement:** 2 – Illiquid Asset Valuation & Uncertainty Calibration