# Final development report

**Project:** Predictive Maintenance Dashboard with Real-Time Alerts

**Directory:** `C:\PredictiveMaintenanceDashboard`

**Delivery state:** locally implemented, running and verified with the exceptions below. Docker configuration is supplied but container execution remains unverified.

## Delivered features and services

Ten exact inventory machines, seven metrics, fourteen simulation scenarios, reproducible100,000-row synthetic history, future-event24h labels, genuine trained Random Forest inference, nine live responsive dashboard pages, REST/Swagger/WebSockets, validation/imputation/quality, statistical drift, bounded batch streaming, SQLite WAL persistence, configurable alert policy, automatic threshold crossing, deduplication/cooldown/hysteresis, concurrent-safe acknowledgement/resolution, actual HTTP receiver/retries/delivery history, CSV export, model evaluation/charts/importance, local lifecycle scripts, Docker services, runbook, academic report and traceability.

Services: backend with local simulator8000, separate model8001, separate receiver8002 and React frontend3000. Compose also provides a standalone simulator and training initializer. Stack: React, TypeScript, Vite, Tailwind, Recharts, Lucide; Python/FastAPI/Uvicorn/Pydantic/SQLAlchemy/SQLite/AsyncIO/HTTPX; scikit-learn/Pandas/NumPy/Joblib/Matplotlib; Pytest/TestClient/Vitest; Docker/Compose configuration. Python dependencies and npm packages are locked.

## Actual model results

Model `rf-24h-773e2eb161`; synthetic dataset100,000 rows. Training57,120, validation17,120, test20,000, with24h purged boundaries. Final uncalibrated Random Forest selected using validation and a live-cadence deployment acceptance constraint.

| Metric | Measured result |
|---|---:|
|Accuracy|96.455%|
|Precision|95.757%|
|Recall|82.135%|
|F1|88.424%|
|ROC-AUC|0.934306|
|PR-AUC|0.904866|
|Brier score|0.039507|
|TN / FP / FN / TP|16583 /120 /589 /2708|
|Dummy baseline accuracy / ROC-AUC|83.515% /0.5|

Rolling features are implemented in the shared causal engine. The deployed model selects current sensors, missing indicators and equipment type because the full rolling-feature candidates failed the independent rapid-cadence regression. This tradeoff and all candidate results are documented in [ML_MODEL.md](ML_MODEL.md).

## Executed verification

- **34Python tests passed**,15backend and19ML; **15frontend tests passed**.
- Strict TypeScript and production Vite build passed; critical Ruff checks passed.
- Actual gradual overheating produced a new automatic alert at77.1326% risk, a matching real HTTP receiver receipt and persisted acknowledgement. Recovery continued processing.
- Full service restart preserved acknowledgement, delivery status, receiver receipt, sensor history and threshold.
- Real diagnostics verified insufficient-data state for missing sensors, stored drift events and two WebSocket reconnect snapshots.
- Final normal workload:50/50 events processed at9.979/s. Final high-rate workload:1100/1100 accepted and processed at**109.755/s**, no drops, HTTP errors, processing failures or inference failures, final queue0. Average measured inference latency2.878ms/event and processing latency70.386ms/event. These are short local measurements.
- IAB visited all nine pages, exercised equipment/details/settings/alert inspection, checked desktop1536x1024 and mobile390x844, captured screenshots and found no console errors during the pass.
- Docker: **not executed; Docker is unavailable**. Local Python3.10.6 was verified; Python3.12 container runtime remains unverified.

Full evidence and limitations: [TEST_REPORT.md](TEST_REPORT.md), [REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md), [DESIGN_REVIEW.md](DESIGN_REVIEW.md).

## Application URLs

- Frontend: http://127.0.0.1:3000
- Backend: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Model readiness: http://127.0.0.1:8001/readiness
- Receiver receipts: http://127.0.0.1:8002/deliveries

The local services are left running for inspection. No external notification destination was configured or contacted.

## Exact commands

Run from PowerShell in the project directory:

```powershell
cd C:\PredictiveMaintenanceDashboard
# Fresh installation, if needed:
.\scripts\setup.ps1
# Start / stop:
.\scripts\start-local.ps1
.\scripts\stop-local.ps1
# Regenerate history and retrain (stop services first):
.\.venv\Scripts\python.exe -m ml.generate_dataset
.\.venv\Scripts\python.exe -m ml.train_model
# Automated verification:
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm.cmd test
npm.cmd run build
Pop-Location
# Real-services checks, while running, sequentially:
.\.venv\Scripts\python.exe -m scripts.verify_live
.\.venv\Scripts\python.exe -m scripts.verify_diagnostics
.\.venv\Scripts\python.exe -m scripts.load_test --rate 110 --seconds 10
# Future Docker deployment, when Docker is installed:
docker compose up --build -d
docker compose down
```

After retraining, start the services again so the model artifact is reloaded. To verify persistence independently, run the live verification, stop/start all services, then execute `python -m scripts.verify_persistence` with the project interpreter.

## Assignment files and demonstration

- Academic report: [ACADEMIC_REPORT.md](ACADEMIC_REPORT.md)
- Deployment, backup/restore and troubleshooting: [RUNBOOK.md](RUNBOOK.md)
- Demonstration: [DEMONSTRATION_GUIDE.md](DEMONSTRATION_GUIDE.md)
- Architecture: [ARCHITECTURE.md](ARCHITECTURE.md)
- API contracts: [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
- Model methodology and all results: [ML_MODEL.md](ML_MODEL.md)

For the professor demonstration, start the application, show the ten-machine fleet/seven sensors/model performance, apply gradual overheating in Settings, observe genuine risk and automatic alert, inspect the real receipt, acknowledge, recover, then demonstrate missing readings, drift and measured load. Explain that acknowledgement does not repair equipment or lower model risk.

## Remaining issues and limitations

Docker/Python3.12 execution remains unverified. The data is synthetic and the model is not industrially certified; false negatives remain. The deployed model's rolling-feature exclusion is an explicit tradeoff. Bounded queues and rolling/alert-arming state are in memory; they are not crash-durable. SQLite has a single writer; performance measurements do not establish sustained production capacity. Management endpoints are unauthenticated and loopback-only. Public use requires authentication/TLS/authorization/rate limits, durable messaging/outbox and controlled external-webhook egress; DNS rebinding is not fully prevented by destination validation alone. External webhook delivery, comprehensive accessibility and cross-browser certification were not performed. Two dependency deprecation warnings remain in test execution.
