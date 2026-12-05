# Verification Status

- Python automated suite: 24 passed.
- Dataset integration script: completed successfully on the uploaded normalized source files.
- Real-observation builder: API/CLI path exercised diagnostically with a hypothetical face-value basis of 100; that basis was not verified from NSE documentation, and generated output was removed.
- Real-source model training path: exercised diagnostically on candidate observations; resulting metrics are not valid market evidence until quote units and price semantics are verified.
- API smoke: health, dashboard summary/analytics, data summary, bond pagination, model metrics, uncertainty metrics and valuation endpoint returned HTTP 200 using local SQLite.
- Frontend JSX syntax: TypeScript JSX transpilation reported zero syntax diagnostics.
- Model artifact: fingerprinted artifact was saved and restored in a fresh process.

Not verified:
- npm ci / Vite production build (registry package was not available in offline cache and online install was interrupted by environment limits).
- Docker Compose startup and live PostgreSQL/Alembic migrations (Docker executable access was denied).
- Full browser interaction, concurrent API throughput and production deployment.

Do not interpret unverified items as passed.
