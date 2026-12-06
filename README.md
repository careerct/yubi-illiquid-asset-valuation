# Yubi – Illiquid Asset Valuation & Uncertainty Calibration

**Yubi Engineering Campus Challenge – Problem 2**

An inference engine for estimating the fair value of non-actively traded fixed-income instruments, accompanied by mathematically grounded uncertainty estimates.

---

## 1. Problem Overview

Illiquid fixed-income instruments do not trade frequently. Consequently, their observed market prices may be unavailable, outdated or insufficient to determine their current fair value.

Traditional valuation approaches can struggle when transaction observations are sparse, market liquidity is low and comparable instruments are limited.

**Objective:** Build an inference engine that estimates the fair value of illiquid fixed-income instruments and provides calibrated uncertainty intervals alongside point estimates.

The system combines financial valuation techniques, machine learning, data preprocessing and uncertainty calibration to produce interpretable valuation outputs.

## 2. Key Features

- **Data ingestion:** Supports CSV, XLSX, XLS and JSON uploads.
- **Data validation:** Validates bond attributes, dates, financial values and supported coupon frequencies.
- **Data preprocessing:** Handles duplicate observations, missing values, liquidity classification and outlier identification.
- **Feature engineering:** Generates features such as time to maturity, price-to-face ratio and liquidity classification.
- **Bond valuation:** Implements discounted cash-flow valuation and fixed-income cash-flow calculations.
- **Machine learning:** Trains a valuation model using historical and synthetic bond observations.
- **Uncertainty calibration:** Uses conformal prediction to generate prediction intervals around point estimates.
- **Model evaluation:** Reports evaluation metrics and performance across rating, liquidity and maturity groups.
- **Dashboard:** Provides valuation history, data-quality information, model metrics and analytics.
- **Persistence:** Uses PostgreSQL for application data and Docker volumes for persistent database storage.

## 3. System Architecture

The application follows a modular client-server architecture.

```text
                 USER
                   |
                   v
          React Frontend
             (Nginx)
            Port 8080
                   |
                   | HTTP / REST API
                   v
          FastAPI Backend
             Port 8000
                   |
        +----------+-----------+
        |          |           |
        v          v           v
    Data       Valuation    ML & Model
  Processing    Engine      Calibration
        |          |           |
        +----------+-----------+
                   |
                   v
             PostgreSQL
               Database
               Port 5432
```

### Technology Stack

| Component | Technology |
|---|---|
| Frontend | React |
| Frontend build | Vite |
| Web server | Nginx |
| Backend | Python, FastAPI |
| Database | PostgreSQL 16.6 |
| Data processing | Pandas, NumPy |
| Machine learning | Scikit-learn and project ML dependencies |
| Uncertainty estimation | Conformal prediction |
| Containerization | Docker and Docker Compose |
| Testing | Pytest |

### Architectural Components

**Frontend:** Provides the user interface for interacting with valuation, data management, model calibration and analytics features.

**Backend:** Exposes REST APIs, handles business logic, performs preprocessing and coordinates valuation and machine-learning operations.

**Valuation Engine:** Calculates fixed-income cash flows and discounted bond values.

**ML and Calibration Module:** Trains the valuation model, evaluates predictions and estimates uncertainty intervals using calibration observations.

**Database:** Stores bond information, transaction observations, valuation history and related application records.

**Docker Compose:** Orchestrates the frontend, backend and PostgreSQL services.

## 4. End-to-End Execution Flow

The application follows this workflow:

1. **Data Ingestion:** Accepts bond observations and relevant financial datasets.
2. **Data Validation:** Checks required fields, numerical constraints, dates and supported financial conventions.
3. **Preprocessing:** Removes duplicate observations, handles invalid records and identifies outliers.
4. **Feature Engineering:** Generates relevant features for valuation and liquidity assessment.
5. **Model Training:** Splits observations chronologically into training, calibration and testing datasets.
6. **Model Calibration:** Uses calibration data to estimate uncertainty bounds.
7. **Valuation:** Generates a point estimate for the selected bond.
8. **Uncertainty Estimation:** Produces prediction intervals to communicate valuation uncertainty.
9. **Evaluation:** Evaluates model performance using test observations and relevant performance groups.
10. **Dashboard:** Presents valuation results, model metrics and data-quality analytics.

## 5. Mathematical and Valuation Approach

### Discounted Cash Flow Valuation

The theoretical value of a fixed-income instrument is calculated as the present value of its future cash flows.

\[
P=\sum_{t=1}^{n}\frac{CF_t}{(1+r_t)^{t}}
\]

Where:

- \(P\) = Estimated bond price
- \(CF_t\) = Cash flow at period \(t\)
- \(r_t\) = Applicable discount rate
- \(n\) = Number of cash-flow periods

### Machine Learning Valuation

The machine-learning component learns relationships between bond characteristics and observed valuation outcomes.

Features include relevant instrument characteristics, maturity information, liquidity indicators and financial attributes.

The model produces a point estimate based on the learned relationships.

### Uncertainty Calibration

The system uses conformal prediction based on calibration residuals.

For a selected miscoverage level \(\alpha\), a calibration quantile \(q\) is calculated from absolute prediction errors.

The prediction interval is:

\[
[\hat{y}-q,\hat{y}+q]
\]

Where:

- \(\hat{y}\) = Model point estimate
- \(q\) = Calibrated uncertainty radius
- \(\alpha\) = Target miscoverage level

This provides an uncertainty estimate in addition to the point valuation.

## 6. Repository Structure

```text
yubi-illiquid-asset-valuation/
│
├── README.md
├── SUBMISSION.md
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── alembic.ini
│
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── nginx.conf
│   ├── public/
│   └── src/
│
├── src/
│   └── backend/
│       ├── api/
│       ├── data_ingestion/
│       ├── preprocessing/
│       ├── valuation/
│       ├── ml/
│       └── ...
│
├── migrations/
├── data/
│   ├── raw/
│   └── processed/
│
├── models/
├── reports/
├── scripts/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── edge_cases/
│   ├── invariants/
│   └── performance/
│
├── setup_windows.bat
├── run_local.bat
└── run_local.sh
```

## 7. Installation and Execution

### Prerequisites

For Docker-based execution:

- Git
- Docker Desktop
- Windows 10/11, Linux or macOS with Docker support
- Internet connection for initial image and dependency downloads

Python, Node.js and PostgreSQL do not need to be installed separately when using Docker Compose.

### Step 1: Clone the Repository

```bash
git clone https://github.com/careerct/yubi-illiquid-asset-valuation.git
```

Navigate into the project:

```bash
cd yubi-illiquid-asset-valuation
```

### Step 2: Start Docker Desktop

Start Docker Desktop and wait until the Docker Engine is running.

### Step 3: One-Command Execution

Run the following command from the project root:

```bash
docker compose up --build -d
```

This command builds and starts the complete application.

Docker Compose starts:

1. PostgreSQL database.
2. FastAPI backend.
3. React frontend served through Nginx.

The backend waits for the database health check and runs database migrations during startup.

### Step 4: Verify Services

```bash
docker compose ps
```

Check the backend health endpoint:

```bash
curl http://localhost:8000/api/health
```

### Step 5: Access the Application

| Service | URL |
|---|---|
| Frontend Dashboard | http://localhost:8080 |
| Backend API | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |
| Health Check | http://localhost:8000/api/health |

### Stop the Application

```bash
docker compose down
```

To start it again without rebuilding:

```bash
docker compose up -d
```

To view application logs:

```bash
docker compose logs -f
```

**Note:** Avoid `docker compose down -v` during normal shutdown because it removes persistent database volumes.

## 8. Local Development Setup (Optional)

For developers who prefer running services without Docker:

### Backend

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend using the project's local startup script:

```powershell
.\run_local.bat
```

The frontend can be installed and run separately from its directory using the scripts defined in `frontend/package.json`.

For a complete local setup, configure PostgreSQL and the required database connection settings.

## 9. Testing and Verification

The project includes automated tests covering unit behavior, integration, financial invariants, edge conditions and inference performance.

Run the test suite:

```bash
python -m pytest -v
```

### Test Coverage

| Test Category | Purpose |
|---|---|
| Unit Tests | Validate individual valuation, calibration and preprocessing components |
| Integration Tests | Verify API and application workflows |
| Edge Case Tests | Validate invalid inputs and unsupported conditions |
| Invariant Tests | Verify mathematical and financial consistency |
| Performance Smoke Tests | Verify repeated inference produces finite results |

### Verified Test Results

Latest recorded test execution:

```text
30 passed, 0 failed
```

The test execution also reported one third-party Starlette/AnyIO deprecation warning.

### Verified Deployment Checks

- Docker backend container started successfully.
- Docker frontend container started successfully.
- PostgreSQL health check passed.
- Backend health endpoint returned `ok`.
- Database connection returned `connected`.
- Model availability returned `true`.
- Frontend returned HTTP status `200`.

## 10. Data Sources and Assumptions

The project uses synthetic bond observations and selected public financial datasets.

The active dataset previously verified during development contained:

- 600 synthetic bond observations.
- 600 accepted records.
- 0 rejected records.
- 0 duplicate records.
- 17 price outliers flagged but not removed.

The project also maintains separate processed financial datasets, including government security yield observations and primary issuance information.

**Important data limitations:**

- Synthetic observations are used for development and model evaluation; they are not actual market transaction evidence.
- Primary issuance records are not treated as secondary-market transactions.
- Payment disclosures are not interpreted as complete rating histories.
- Missing trade-frequency information is not automatically interpreted as high liquidity or illiquidity.
- Model performance on synthetic observations does not establish accuracy against real illiquid-market transactions.

## 11. Reproducibility and Engineering Considerations

- Docker Compose coordinates application services.
- Database migrations manage schema initialization.
- PostgreSQL volumes preserve database data across normal container restarts.
- Chronological data splitting reduces future-information leakage.
- Calibration and test observations are separated from training data.
- Invalid valuation inputs are rejected rather than silently converted into valid-looking values.
- Outliers are flagged for investigation instead of automatically being removed.
- Source labels are retained to distinguish synthetic, public and user-supplied observations.

## 12. Future Improvements

- Integrate more verified secondary-market transaction data.
- Improve model validation using independent real-market observations.
- Add broader stress testing across market and liquidity regimes.
- Expand uncertainty calibration analysis and empirical coverage monitoring.
- Improve model persistence and retraining workflows.
- Add additional monitoring for data drift and valuation performance.

## 13. Repository and Submission

**Project:** Yubi Engineering Campus Challenge – Problem 2

**Title:** Illiquid Asset Valuation & Uncertainty Calibration

**GitHub Repository:**

https://github.com/careerct/yubi-illiquid-asset-valuation

---

*Developed as part of the Yubi Engineering Campus Challenge.*
