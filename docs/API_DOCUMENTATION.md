# API reference

Local base URL: `http://127.0.0.1:8000`. Interactive, generated request schemas are at `/docs`; OpenAPI JSON is at `/openapi.json`.

This is a synthetic academic environment. Simulation, ingestion, settings and alert-management routes have no authentication. Bind to localhost. Before public exposure add authenticated users, roles, rate limits, CSRF controls where appropriate, TLS, audit identity, and network restrictions. CORS is an origin allowlist, not authentication.

## Live snapshot and machine contracts

`GET /api/snapshot` returns `{type:"snapshot",timestamp,machines,alerts,metrics,settings,drift,data_quality}`. `WS /ws/live` sends the same complete snapshot about once per second. The timestamp serves as a heartbeat; a text `ping` receives `{type:"pong",timestamp}`. Clients must replace their current snapshot, bound chart history, reconnect with backoff and recover by requesting a new snapshot. Each connection has one send in flight with a five-second timeout. An Origin header, when present, must match `CORS_ORIGINS`.

Machine objects contain `machine_id`, `id`, `name`, `equipment_type`/`type`, `status`, `failure_probability`/`probability`, `sensors`, `latest_reading`, `timestamp`/`last_seen`, `scenario`, `active_alerts`, `data_age_seconds` and `data_freshness`. Sensor keys are temperature, vibration, pressure, rpm, voltage, current and lubrication_level. A missing sensor remains null in raw observations. Model imputation is causal and shared with training. Missing observations are marked insufficient_data; no model/warmup produces null probability. Stream age above 15 seconds produces stale_sensor_data and above 60 seconds produces offline. operational_status is maintenance during recovery, failed in the failure scenario, and running otherwise; fresh recovery equipment has maintenance status. Classification for valid predictions is healthy below .4, warning from .4 through the configured threshold, critical strictly above that threshold.

| Method and route | Response and options |
|---|---|
| GET `/api/health` | `{status:"ok",timestamp,environment:"simulation"}`; process liveness |
| GET `/api/readiness` | `{ready:true,database,model}`; 503 if trained model service unavailable |
| GET `/api/system/metrics` | Runtime counters, queue depth, actual five-second throughput, measured inference and processing latency, missing rate, delivery counts and model/database status |
| GET `/api/machines` | Array of ten machine objects |
| GET `/api/machines/{machine_id}` | One machine; unknown ID returns 404 |
| GET `/api/machines/{machine_id}/sensors` | Latest raw seven sensors, equipment ID and UTC timestamp |
| GET `/api/machines/{machine_id}/history` | Chronologically ordered sensor rows with real probability; `limit=200` (1–5000), `offset=0`, `since`, `until`, `hours` (>0 through168) |
| GET `/api/machines/{machine_id}/prediction` | Latest probability, model version, timestamp, status |
| GET `/api/machines/{machine_id}/predictions` | Prediction history, chronological within page; limit/offset/since/until |

Historical timestamps require ISO-8601 with timezone; naive or reversed ranges return 422. They normalize to UTC. `hours` applies only if `since` is absent. Pagination selects the most recent matching page and then reverses it for chart rendering.

## Alerts

Alerts originate from genuine successful predictions strictly above `threshold`, after warmup. An existing unresolved alert suppresses duplicates. Re-arming requires a probability below threshold minus .1 and a configurable cooldown. Acknowledgment and resolution persist independently of model inference. Hysteresis state is in memory; active persisted alerts continue to suppress duplicates after restart.

| Method and route | Behavior |
|---|---|
| GET `/api/alerts` | Array newest first; limit1–5000, offset, optional status and machine_id. Status filtering applies to the selected page. |
| GET `/api/alerts/{alert_id}` | Alert and persisted delivery_attempts; 404 if absent |
| POST `/api/alerts/{alert_id}/acknowledge` | Changes active status to acknowledged; already-resolved alerts stay resolved |
| POST `/api/alerts/{alert_id}/resolve` | Stores resolved status and resolved_at |
| GET `/api/reports/alerts` | CSV; optional machine_id/since/until; maximum100000 rows |

An alert contains id/alert_id, machine_id/name, probability/failure_probability, threshold, prediction_window_hours=24, severity, status, timestamp, message, recommended_action, model_version, delivery_status and attempts. Delivery uses actual HTTP POST with three total attempts, exponential retry delays, persisted status code/error and no redirect following. Pending deliveries resume at startup. Exhausted failed deliveries remain visible for diagnosis.

The independent receiver runs at `127.0.0.1:8002`. `POST /webhook` accepts an alert with required alert_id, machine_id and failure_probability, persists an idempotent receipt and returns `{received:true,alert_id}`. `GET /deliveries` lists actual receipts. `GET /health` is receiver liveness.

The default `WEBHOOK_URL` is the local receiver. Configuration allows the bundled receiver (`localhost`/`127.0.0.1`/`webhook`, port8002, path/webhook) or public HTTPS. Userinfo, fragments, private/reserved resolved destinations and redirects are rejected. DNS is rechecked on each attempt. For production, use a destination allowlist and egress proxy to eliminate DNS rebinding/time-of-check risks; do not expose configuration to untrusted callers.

## Model and diagnostics

| GET route | Response |
|---|---|
| `/api/model/metrics` | Actual evaluation_metrics.json; 503 if artifacts missing |
| `/api/model/metadata` | Actual model_metadata.json |
| `/api/model/feature-importance` | Actual feature_importance.json; global importance is not an individual causal explanation |
| `/api/model/charts/{name}` | PNG allowlist: confusion_matrix.png, roc_curve.png, precision_recall_curve.png |
| `/api/data-quality` | Counters, recent quality events and stale equipment IDs |
| `/api/drift` | Stored drift observations; limit1–5000 and offset |
| `/api/reports/sensors` | Raw readings CSV; machine_id/since/until; maximum100000 rows |

Drift is a rolling sensor-mean z-score against that equipment's training distribution. Minimum sample count and observation window are configurable. Scores above2.5 warn and above4 are critical. Distribution shift is not definitive hardware failure. Training references contain degradation cycles; sensitivity reflects that reference distribution.

The internal model service listens on8001: GET `/health`, GET `/readiness`, GET `/metadata`, POST `/predict` with `{events:[rawEvents]}`. Its batch response is `{predictions:[{machine_id,probability,model_version,warmup,inference_latency_ms,error?}],model_version}`. Unavailable artifacts return503, never fabricated probability. Keep this stateful causal inference service single-worker; scale by routing each machine consistently to one owner.

## Settings and simulation

GET `/api/settings` returns `{threshold,cooldown,simulation_speed,drift_window,drift_min_samples}`. PATCH accepts any subset: threshold.4–.99; cooldown0–86400seconds; simulation_speed.1–200; drift_window20–2000; drift_min_samples10–1000 and not above drift_window. Unknown keys or invalid values return422. Settings persist.

GET `/api/simulation/status` returns `{running,speed,scenarios,environment,machines:[{machine_id,scenario}]}`. POST `/api/simulation/start` and `/stop` toggle generation without stopping inference. POST `/api/simulation/scenario` accepts `{machine_id,scenario}`. Scenarios: normal, overheating, vibration, pressure, overload, electrical, lubrication, multiple, missing, drift, spikes, failure, recovery, high_velocity. High_velocity selects ten readings/second/machine. POST `/api/simulation/reset` restores all scenarios to normal and speed1; it preserves historical evidence and alerts. These are simulated controls, never industrial equipment commands.

POST `/api/ingestion/events` accepts one raw event, an array or `{events:[...]}` with up to1000objects. Raw fields: event_id, machine_id, timezone-aware timestamp and seven nullable sensors. Unknown keys, nonfinite/impossible readings, future timestamps over60seconds and unknown machines reject. Short missing fields are allowed. Response202: `{accepted,rejected:[{event_id,error}],queue_depth}`. Entirely rejected batches return422 or429 when queue capacity is exhausted. Retry429 with backoff; the queue is bounded at5000 by default. Duplicate event IDs reject. Late/equal machine timestamps are recorded as out_of_order and excluded from inference. History retention defaults to168hours.

## Operational constraints

SQLite WAL supports one writer at a time; writes are batched and indexed but this is not an industrial distributed stream processor. Runtime counters reset on restart, historical alerts/readings/settings persist. The machine cache and causal model windows rebuild after service restart, requiring warmup. Retention pruning runs every30seconds. CSV exports are bounded. Error details are for local diagnostics and should be redacted in public production APIs.

