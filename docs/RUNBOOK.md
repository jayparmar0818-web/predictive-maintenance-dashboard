# Deployment runbook

## Fresh Windows installation

Use Python 3.10+ and Node 22+; Python 3.12 is the deployment target. This workstation supplied Python 3.10.6. No system software or Windows services are installed by the project.

```powershell
cd C:\PredictiveMaintenanceDashboard
.\scripts\setup.ps1
.\scripts\start-local.ps1
```

Setup creates a local virtual environment, installs `requirements.lock` and `frontend/package-lock.json`, and trains the model. Startup also trains if the artifact is absent. Keep ports 3000 and 8000–8002 free. Services bind to 127.0.0.1. The local backend includes its sensor simulator; it runs without an open browser.

Dashboard: http://127.0.0.1:3000. API: http://127.0.0.1:8000. Swagger: http://127.0.0.1:8000/docs. Model readiness: http://127.0.0.1:8001/readiness. Receiver receipts: http://127.0.0.1:8002/deliveries.

## Stop, restart and inspect

```powershell
.\scripts\stop-local.ps1
.\scripts\start-local.ps1
Get-Content logs\backend.err.log -Tail 40
Invoke-RestMethod http://127.0.0.1:8000/api/readiness
```

Launch scripts record only project PIDs in `.run/`, hide helper windows and write logs to `logs/`. Stop the processes before modifying artifacts or restoring databases. A forced Windows process stop may leave queued events unprocessed; Uvicorn's interactive Ctrl+C and Compose stop use graceful shutdown.

## Docker deployment

Docker was unavailable on the build workstation. **Image build, Python 3.12 execution, health checks, volume permissions and Compose startup remain unverified.** Configuration provides separate training, model, backend, simulator, webhook and frontend services.

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f backend simulator model
docker compose stop
docker compose start
docker compose down
```

Only frontend 3000 and backend 8000 are published, both on loopback. Named volumes preserve historical data, models and webhook receipts. `down` preserves volumes; do not add `-v` unless you intend permanent data removal. The initialization service preserves an existing model and trains when it is absent. To explicitly retrain in Docker, stop backend/model, run `docker compose run --rm init-model python -m ml.train_model`, then restart dependent services. SQLite WAL needs local storage and one backend worker.

## Configuration

`.env.example` lists environment variables. Local scripts inherit PowerShell environment variables; they do not automatically load `.env`. For example, set `$env:QUEUE_CAPACITY='5000'` before startup. Compose reads root `.env` for interpolation of the external webhook override. Default local receiver is http://127.0.0.1:8002/webhook; Compose uses http://webhook:8002/webhook. Do not copy the example local receiver URL into Compose `.env` unchanged.

Use Settings in the dashboard to update threshold, cooldown, simulation speed and drift windows. These settings persist in SQLite. Threshold defaults to 0.7; warning begins at 0.4. Missing/stale/unavailable predictions have explicit states.

External webhooks are opt-in via `WEBHOOK_URL`, require public HTTPS addresses and reject embedded credentials, private addresses and redirects. Hostnames are checked on each retry. DNS validation alone does not prevent DNS rebinding; before public deployment use an outbound allowlist/proxy, authentication, authorization, TLS, request/rate limits and secret management. The local application is unauthenticated and intended for a trusted workstation.

## Retrain

```powershell
.\scripts\stop-local.ps1
.\.venv\Scripts\python.exe -m ml.generate_dataset
.\.venv\Scripts\python.exe -m ml.train_model
.\scripts\start-local.ps1
```

Training overwrites `ml/artifacts/`; archive that directory first if comparing versions. It reads `data/historical.csv` if present. Keep the model and metadata together. Restart the model service after retraining. Never load an untrusted Joblib file.

## Backup and restore

Stop services, then copy `data/` and `ml/artifacts/` to a chosen backup directory. Copy all SQLite sidecar files with the database if present. For an online backup use SQLite's backup API rather than copying a live database file. Restore only while services are stopped, replace the matching files, then restart and check readiness, machine history and receiver receipts. Docker volumes need the same coordinated snapshot; do not copy a mounted live WAL database.

## Tests and measurements

```powershell
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm.cmd test
npm.cmd run build
cd ..
.\.venv\Scripts\python.exe -m scripts.verify_live
.\.venv\Scripts\python.exe -m scripts.load_test --rate 110 --seconds 10
```

Run the live workflow and load test sequentially: both control simulation. The load test temporarily stops the built-in producer, submits real HTTP events, waits for drain, and restores its prior running state.

## Recovery and troubleshooting

- Missing dependencies: rerun setup from the project root. Use project-local `python`, not a different global interpreter. Downloads require network access.
- Model unavailable: inspect model logs and readiness; ensure all artifacts exist and match the installed scikit-learn version; retrain and restart.
- Browser disconnected: verify frontend and backend listeners, inspect `logs/`, reload once. WebSocket reconnect uses exponential backoff and initial REST resynchronization. Chart updates are throttled.
- Missing readings: verify simulation is running, selected scenario, queue depth and validation diagnostics. Missing data is not healthy equipment.
- Port conflict: stop the existing project session or choose consistent ports/proxy settings; startup should not silently migrate to another port.
- Restricted automation environments: localhost sockets may require execution outside the tool sandbox. This is an execution-environment constraint, not a reason to change firewall or machine configuration.
- Docker absent: use the verified local workflow. Installation of Docker is a separate user-managed prerequisite.
- Service failure: inspect structured errors, restart the failed service, check readiness and queue behavior. Pending webhook deliveries resume; bounded queues and feature windows are memory-only and warm up after restart.

## Performance and production limits

The recorded benchmark is a short local workload, not a sustained capacity guarantee. In-memory histories are bounded, so very high cadence can shorten the effective one-hour feature window. SQLite has one writer; retained history is limited to seven days by default. Use PostgreSQL, partitioned durable Kafka ingestion, authenticated APIs, durable feature/alert state, monitored outbox delivery and externally validated industrial data before broader deployment. Synthetic model probabilities cannot guarantee real failures.
