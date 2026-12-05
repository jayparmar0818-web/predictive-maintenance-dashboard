# Predictive Maintenance Dashboard with Real-Time Alerts

A complete local academic platform that turns simulated industrial sensor streams into genuine Random Forest failure estimates, a live monitoring dashboard, and persistent webhook alerts.

The business problem is identifying equipment that merits inspection before an unexpected outage. This project demonstrates the data, model and alert workflow using **synthetic data**. It is not a certified industrial safety system, and model probabilities are estimates rather than guaranteed outcomes.

## Open the running application

- [Dashboard](http://127.0.0.1:3000)
- [Backend health](http://127.0.0.1:8000/api/health)
- [Interactive API documentation](http://127.0.0.1:8000/docs)
- [Webhook receipts](http://127.0.0.1:8002/deliveries)

![Actual dashboard](docs/design/student-dashboard-desktop.jpg)

## Features and implementation

- Ten named industrial machines and seven sensor metrics with correlated noise and fourteen simulation scenarios.
- Reproducible 100,000-row historical CSV; targets derived from subsequent actual simulated failure events within 24 hours, with censored tails excluded.
- Random Forest, DummyClassifier baseline, purged temporal splits, validation selection, calibration assessment, measured evaluation charts and versioned model artifacts.
- Separate FastAPI model service; unavailable model states never substitute random predictions.
- Bounded asynchronous ingestion, validation, missing indicators, median/short-gap imputation, duplicate/out-of-order handling, batch inference and storage.
- SQLite WAL persistence for machines, readings, predictions, alerts, delivery attempts, drift, quality, settings and metadata.
- Threshold alerts above 0.7 by default, cooldown, hysteresis, acknowledgement/resolution, real HTTP delivery, retries and a separate persistent receiver.
- Per-equipment statistical drift diagnostics, retention, queue depth, inference latency and measured throughput.
- Nine responsive React pages with a simple light theme and tab navigation: Overview, Equipment, Equipment details, Live monitor, Predictive analytics, Alert center, Model performance, Data quality and Settings.
- WebSocket snapshots, reconnect/backoff, heartbeat, bounded chart histories, CSV exports and working simulation/settings controls.

## Stack and services

React 19, TypeScript strict mode, Vite, Tailwind CSS, Recharts and Lucide; Python, FastAPI, Uvicorn, Pydantic, SQLAlchemy, SQLite, AsyncIO and HTTPX; scikit-learn, Pandas, NumPy, Joblib and Matplotlib; Pytest, FastAPI TestClient and Vitest. Dependencies are locked in `requirements.lock` and `frontend/package-lock.json`.

Local execution uses four processes: backend with built-in simulator (8000), model (8001), receiver (8002), and frontend (3000). Docker separates the simulator and adds an initialization/training service. Docker targets Python 3.12; this workstation's available Python 3.10.6 was used for local verification.

## Start and stop

Prerequisites: Python 3.10+ and Node 22+. From PowerShell:

```powershell
cd C:\PredictiveMaintenanceDashboard
.\scripts\setup.ps1          # first installation; downloads local dependencies and trains
.\scripts\start-local.ps1
.\scripts\stop-local.ps1
```

For Docker, when Docker Desktop and Compose are available:

```powershell
docker compose up --build -d
docker compose down
```

**Docker runtime verification is incomplete because Docker is unavailable here.** Configuration is supplied; do not treat local test results as container test results.

## Train, test and demonstrate

```powershell
.\.venv\Scripts\python.exe -m ml.generate_dataset
.\.venv\Scripts\python.exe -m ml.train_model
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm.cmd test
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m scripts.verify_live
.\.venv\Scripts\python.exe -m scripts.verify_diagnostics
.\.venv\Scripts\python.exe -m scripts.load_test --rate 110 --seconds 10
```

Restart services after retraining. Execute scripts that change simulation sequentially. The demonstrated workflow uses gradual overheating, actual model inference, automatic alert creation, a real receiver receipt and persisted acknowledgement. See the [demonstration guide](docs/DEMONSTRATION_GUIDE.md).

The final measured model results and methodology are in [model documentation](docs/ML_MODEL.md). Full executed test, runtime and benchmark evidence is in [test report](docs/TEST_REPORT.md), including the initial integration failures and subsequent corrections. The 110-event/second paced workload processed 1,100 events at **109.76 events/second**, with zero rejected events, processing failures or inference failures in the final recorded run.

## Documentation

- [Deployment runbook and troubleshooting](docs/RUNBOOK.md)
- [Architecture and scaling](docs/ARCHITECTURE.md)
- [API reference](docs/API_DOCUMENTATION.md)
- [Academic project report](docs/ACADEMIC_REPORT.md)
- [Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md)
- [Design verification](docs/DESIGN_REVIEW.md)

## Configuration and limitations

See `.env.example` and the runbook for environment variables. Local scripts inherit shell variables; they do not load `.env`. Settings persist in SQLite. External webhooks are sent only when explicitly configured; the default receiver is local. Keep services on localhost: management APIs have no authentication. Public deployment requires authentication, TLS, authorization, rate limits and controlled webhook egress.

This model is trained on synthetic equipment, not representative factory measurements. Validation exposed a sampling-cadence weakness in rolling-feature forests. Shared rolling features remain implemented, but the deployed forest selects current sensors, missing indicators and equipment type for demonstrated cadence robustness. Its recall and Brier score are reported honestly. In-memory queues/windows restart empty; SQLite is a single-writer database; the short load test does not establish sustained industrial capacity. See the runbook for backup/restore, recovery and production scaling.

AI assistance was used to develop this project. Adapt disclosure to your institution's academic-integrity policy, review the code and explain the measured limitations in your own words.
