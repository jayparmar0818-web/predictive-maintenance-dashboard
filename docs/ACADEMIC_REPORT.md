# Predictive Maintenance Dashboard with Real-Time Alerts

## Abstract

This project implements an end-to-end predictive maintenance demonstration for ten virtual industrial machines. Seven sensor measurements flow through a bounded asynchronous ingestion pipeline, validation, causal feature computation, a trained Random Forest model, SQLite storage and WebSocket dashboard updates. A risk threshold automatically creates persistent alerts and sends HTTP webhooks to a separate receiver. Historical labels represent actual simulated failures within the following 24 hours. The dataset contains 100,000 synthetic observations. The deployed model achieved 96.455% accuracy, 95.757% precision, 82.135% recall and ROC-AUC 0.9343 on the untouched temporal test set. These results describe synthetic data only.

## Introduction and problem statement

Industrial equipment deterioration can cause interruptions, repair costs and safety risks. Reactive maintenance responds after failure; scheduled maintenance can inspect healthy equipment unnecessarily. Predictive maintenance uses available operating measurements to estimate future failure risk and help prioritize inspection. This assignment explores the complete software workflow, including invalid readings, unavailable models, delivery failures and operator response, rather than a classifier in isolation.

The project does not establish real industrial reliability. The simulator, labels and model all reflect a designed synthetic process. It should be used for teaching, software evaluation and explaining engineering tradeoffs.

## Objectives and requirements

The functional objectives are continuous sensor ingestion, seven metrics, ten machines, a genuine 24-hour binary model, live monitoring, configurable risk alerts, a real webhook receiver, persistent operator actions and nine working application pages. Nonfunctional objectives include bounded memory, validation, responsive rendering, temporal leakage prevention, measured performance, modular source, tests and reproducible deployment instructions. `REQUIREMENTS_TRACEABILITY.md` maps these to implementation and execution evidence.

## System architecture

The historical path produces failure events and labeled CSV records, engineers causal features, trains/evaluates the classifier and saves versioned artifacts. The live path generates events independently of the browser, validates them, queues accepted events, calls a separate model service and persists readings/predictions in batches. Statistical drift monitoring and alert evaluation consume those results. WebSocket snapshots synchronize the React application. A separate HTTP receiver stores alert receipts.

`ARCHITECTURE.md` contains the Mermaid diagram. Each service has a distinct responsibility: simulation, backend processing/API, model inference, presentation or webhook receipt. Local development combines the simulator's producer task with the backend process; Compose separates it into its own service.

## Sensor simulation

The inventory consists of Hydraulic Press, Industrial Conveyor, CNC Milling Machine, Industrial Compressor, Cooling Pump, Electric Motor, Industrial Fan, Injection Molding Machine, Industrial Turbine and Production Mixer. Each has an ID and operating baseline. Temperature, vibration, pressure, rotation speed, voltage, current and lubrication vary with shared load noise and individual noise. Degradation scenarios change related metrics. Missing values, drift, spikes, recovery, failure and high-velocity operation are also available.

The default is one reading per machine per second. Scenario speeds are educational time acceleration, not an assertion about the physical speed of machine wear. Events contain UUIDs and UTC timestamps.

## Data engineering methodology

The ingestion contract rejects malformed events, unknown machines, invalid timestamps, nonfinite numbers and impossible ranges. Duplicate IDs are checked against queued and persisted events. Older timestamps are excluded from causal inference and logged as quality events. Missing sensors remain visible as missing; the feature engine uses previous valid values for short gaps and training medians otherwise, accompanied by missing indicators. Missing predictions are never silently assigned zero risk.

The bounded queue applies rejection/backpressure rather than unlimited memory growth. Processing groups events for batch inference and database writes. Metrics expose acceptance, processing, rejection, failures, queue depth and latency. Time-indexed SQLite tables support history and exports, and retention limits old readings/predictions/quality data. Statistical drift compares recent per-machine sensor means with normal training references using standardized deviations and minimum sample requirements. Distribution change is explicitly distinguished from proven hardware failure.

## Machine learning methodology

Failure schedules are generated independently of sensor thresholds. Simulated equipment passes through operating and degradation cycles before recorded failure events. A record's binary label is one if a later failure lies within its next 24 hours. Records without complete future observation are excluded. Failure timestamps, labels and future observations are excluded from inference features.

The shared feature engine computes normalized current sensors, missing indicators, equipment type, rolling mean/std/min/max, temperature and vibration rates, pressure fluctuations, electrical load and lubrication trends. It partitions history by machine and only uses the current or previous observations. Histories are bounded and machines warm up before publishing probabilities.

Training uses temporally ordered training, validation and test partitions with 24-hour boundary purges. Class imbalance is handled through balanced Random Forest sampling. Candidate models differ in leaf size and feature subset. A DummyClassifier provides a measured baseline. Probability calibration is assessed on separate portions of validation with an additional purge and retained only when it improves held-out validation Brier score.

A significant integration finding was that rolling-feature forests performed well on historical cadence but underreacted to rapid degradation after a long high-frequency normal history. A deployment regression reproduced that weakness. The delivered model selects current sensors, missing indicators and equipment type; all causal rolling features remain implemented but are excluded from this model's selected input subset. Candidate rejection and the associated reduction in test performance are recorded in metadata. No sensor risk, probability or metric was manually overridden to pass the demonstration.

The final model does not use calibration because it worsened held-out validation Brier score. The untouched test set was used for final reporting, not hyperparameter fitting. Detailed sizes, class counts, boundaries and candidate results are in `ML_MODEL.md` and the JSON artifacts.

## Dashboard implementation

React with strict TypeScript and Vite provides a responsive application with a simple light theme and plain navigation tabs. Recharts displays persisted history and live trends; Lucide supplies control icons. The interface includes overview, equipment management, equipment details, live sensor monitor, analytics, alert center, model performance, system/data quality and settings/simulation. Filters, grid/table switching, history ranges, CSV exports, acknowledgement/resolution and settings are connected to the backend.

WebSocket connections receive initial snapshots and ongoing updates, reconnect with exponential backoff and recover state through REST. Chart histories and render frequency are bounded. Pausing the visual monitor leaves backend ingestion active. Missing, stale, warm-up and unavailable-model states are distinct from healthy equipment.

## Alert implementation

Predictions above the default 0.7 threshold generate critical alerts. A 0.4 warning boundary, threshold crossing state, active-alert deduplication, configurable cooldown and hysteresis reduce repeated notifications. Alerts persist in SQLite. Operator acknowledgement and resolution update persisted lifecycle fields. Atomic database patches prevent concurrent HTTP delivery updates from overwriting operator response.

HTTPX sends actual POST requests to the receiver. Every attempt records its HTTP result or error, with bounded retry/backoff. The receiver stores idempotent receipts. The dashboard shows actual delivery status; it never infers success merely from alert creation. External destinations require explicit environment configuration, public HTTPS validation and production egress controls.

## Docker deployment

The configuration includes training initialization, model serving, backend, external simulator, frontend and receiver. Named volumes preserve artifacts, main data and receipts. Health/readiness checks control startup ordering, images use non-root users and only necessary loopback ports are published. Docker was not installed on this workstation, so container execution and the Python 3.12 environment remain unverified. The local Python 3.10 environment was used for executable verification. `RUNBOOK.md` documents both workflows and recovery.

## Testing methodology and actual results

Pytest tests exercise labels, preprocessing, feature causality, generator/scenarios, model inference, threshold/cooldown/hysteresis, validation, database persistence, API lifecycle, WebSocket snapshots, delivery retry and concurrent lifecycle updates. Vitest exercises rendering, loading/error states, machine selection, filters, live state, alerts, settings, simulation and WebSocket lifecycle. Browser testing uses the actual in-app browser against localhost, with desktop and mobile screenshots and all nine pages inspected. Exact executed counts appear in `TEST_REPORT.md`.

The real-services verification ran gradual overheating, observed changing genuine model probabilities, generated an alert, checked a matching HTTP receiver receipt, acknowledged the alert and confirmed continuing processing during recovery. Separate diagnostics verified missing-data status, statistical drift and WebSocket reconnection. Saved JSON files retain actual run evidence. A paced 110-events-per-second workload submitted and processed all 1,100 events without rejection or processing failures; the final measured rate and latencies are stored in `load-test-110-results.json`.

## Model results

At threshold 0.7, the final model achieved accuracy 0.96455, precision 0.957567, recall 0.821353, F1 0.884245, ROC-AUC 0.934306, PR-AUC 0.904866 and Brier score 0.039507. The confusion matrix contained 16,583 true negatives, 120 false positives, 589 false negatives and 2,708 true positives. High accuracy partly reflects the negative class majority; recall and false negatives matter when explaining missed failures. The baseline, class distribution and evaluation charts are included in the model artifacts and application.

## Limitations and future improvements

Synthetic distributions cannot establish real-world predictive reliability or safety. The model can miss failures and produce false alarms. Estimates under shifted sampling cadence or machine conditions need validation. Feature windows and queues are in memory; restart causes warm-up and loses queued state. SQLite is a single-writer database and the benchmark was short. Authentication, role-based permissions, durable outbox/queueing, model monitoring, validated calibration, labeled industrial datasets, PostgreSQL, Kafka and multi-worker serving are appropriate future work. External webhook validation needs a controlled egress boundary against DNS rebinding. Docker runtime acceptance remains outstanding.

## Conclusion

The platform demonstrates a working chain from synthetic event generation through genuine ML inference to live presentation and actual webhook delivery. Its most important engineering result is that evaluating the classifier in isolation was insufficient: a live-cadence regression exposed a weakness that required an explicit feature-selection tradeoff. The deliverable retains measured results and disclosures so the demonstration can be explained and reproduced without fabricated claims.

## References and disclosure

- [scikit-learn temporal cross-validation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html): time ordering and separation of future observations.
- [scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration): probability assessment and validation.
- [SQLite write-ahead logging](https://www.sqlite.org/wal.html): storage concurrency and WAL operational limits.
- [FastAPI documentation](https://fastapi.tiangolo.com/), [React documentation](https://react.dev/), [Docker Compose documentation](https://docs.docker.com/compose/): implementation technologies.

AI assistance was used to implement and document the assignment. The student should follow institutional disclosure rules, independently review the source and explain the synthetic-data assumptions and measured limitations.
