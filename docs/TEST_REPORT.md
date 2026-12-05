# Executed test report

Executed on 5 December 2026 using this workstation's Python 3.10.6, Node25.6.1 and npm11.9. All network tests used only localhost. Restricted-tool sandbox sockets initially blocked TestClient and service startup; executing the project processes with working local networking resolved that environmental issue without changing firewall, registry or system services.

## Automated Python checks

` .\.venv\Scripts\python.exe -m pytest -q `

**34 passed in7.51seconds**: 15 backend tests and19 ML tests. The run emitted two third-party deprecation warnings (OpenTelemetry logs import and Starlette's HTTPX TestClient integration); neither failed a test. Tests cover generation, labels, causality, isolation, missing data, warm-up, live-cadence regression, genuine inference, validation, duplicate/out-of-order events, threshold/cooldown/hysteresis, SQLite, settings/lifecycle/restart, HTTP retry, WebSocket snapshots, model-to-persistence integration and concurrent alert resolution during delivery.

` .\.venv\Scripts\python.exe -m ruff check backend ml shared simulator webhook_receiver scripts `: **passed**. Python source formatted with Ruff. The checks select critical syntax/undefined-code errors rather than claiming a complete style/security audit.

## Frontend checks

From `frontend/`: `npm.cmd test` — **15 passed in2files** (2.22seconds). Eleven UI tests cover overview/loading/errors/equipment/filtering/live counts/alerts/settings/simulation/pause. Four hook tests cover initial snapshot, bounded live update, reconnect/backoff, heartbeat and cleanup.

`npm.cmd run build` — **passed**, including strict TypeScript checking and Vite production build. Final chunks: charts395.08kB, React196.94kB, application43.35kB before compression; no chunk-size warning. This is build evidence, not Docker evidence.

## Genuine live-services acceptance

`python -m scripts.verify_live` — **passed** with the actual trained model, backend, SQLite and separate HTTP receiver. The final run automatically generated alert `8cd50ad3-6f1f-4d7d-a16d-2e4d7832d072` at probability **0.7713257133**, above threshold0.7, using model `rf-24h-773e2eb161`. Observed overheating temperatures rose from65.888 to95.590°C and sampled model risks changed from0.1372 through0.3940 to0.9955. The alert threshold crossing and the later sampled risk differ because processing continued between observations.

The script verified a matching actual HTTP receiver receipt, persisted acknowledgement and continuing processing during recovery. It resolves earlier test alerts and temporarily disables cooldown for repeatability; it does not change the threshold or model probabilities. See `live-verification-results.json`.

`python -m scripts.verify_persistence`, after stopping and restarting all local services — **passed**: acknowledged status, delivered status, matching receiver receipt, sensor history and threshold0.7 survived. See `persistence-verification-results.json`.

`python -m scripts.verify_diagnostics` — **passed**: missing data was `insufficient_data` with `missing` quality, machine003 drift warnings were stored, and two independent real WebSocket connections each received ten-machine snapshots. See `diagnostics-verification-results.json`.

## Measured streaming load

Final records after ordered readiness startup:

| Workload | Submitted | Accepted | Processed | Rejected | Processed/s | Queue at end | Processing/inference failures |
|---|---:|---:|---:|---:|---:|---:|---:|
|10/s for5s|50|50|50|0|9.979|0|0/0|
|110/s for10s|1100|1100|1100|0|109.755|0|0/0|

Final high-rate submission took10.01585seconds; complete drain took10.02228seconds. The measured rolling average inference latency was2.878ms/event; processing latency was70.386ms/event. Both runs recorded zero HTTP errors. Latency fields are the backend's bounded rolling averages at test completion, not a percentile distribution. The benchmark pauses the normal producer and uses paced real HTTP batches of ten events. Results are hardware/workload-specific short runs, not sustained industrial capacity guarantees.

Evidence: `load-test-normal-results.json` and `load-test-110-results.json`. `load-test-results.json` retains the earlier100/s attempted run (1000/1000 processed at99.876/s); the final delivered-model benchmark is the110/s file.

## Browser verification

The in-app browser initially timed out while a sandbox-launched frontend held the port. Restarting the frontend with working localhost networking allowed direct IAB testing; no Playwright-browser fallback was required. All nine pages were visited. Equipment selection showed seven genuine sensor cards and historical charts; model performance loaded actual artifacts; quality showed persisted warnings; a genuine acknowledged/delivered alert was opened; changing cooldown61→60 produced successful persisted settings responses. Console error inspection returned no errors during the page pass.

Desktop1536x1024 and mobile390x844 were checked. Mobile document width equaled390px with no horizontal overflow. Screenshots are in `docs/design/`; `DESIGN_REVIEW.md` records the concept comparison and fixes. This is manual browser evidence and15frontend automated tests; no separate Playwright E2E suite is claimed.

## Failures found and corrected

- Windows sandbox socket blocking: moved only project execution to permitted local networking.
- Python3.10 `fromisoformat` rejecting trailingZ: normalized timestamps and added regression coverage.
- Historical-cadence forest masking accelerated faults: rejected candidates using an explicit deployment cadence test, selected supported features, retrained and reported reduced test metrics honestly.
- Asynchronous delivery overwriting acknowledgement/resolution: atomic delivery/lifecycle patches and concurrent regression test.
- Startup inference attempts before model readiness: ordered local startup now waits for service readiness; refreshed benchmarks record zero inference failures.
- Excessive overview height, misleading red priority strip for healthy equipment, mobile menu inheritance and raw simulation JSON: tightened layout and corrected state/presentation.

## Remaining verification limits

Docker is absent. Image builds, Compose startup, volume behavior and Python3.12 runtime execution remain **unverified**. External public webhook delivery was not attempted; only the bundled local receiver was used. Not every scenario has its own full browser-to-receiver run, and no real industrial dataset or safety certification is implied. In-memory queue/window/arming state is not durable across process failure. Full sustained-load, security, accessibility and cross-browser certification were not performed.
