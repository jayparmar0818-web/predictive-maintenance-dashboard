# Requirements traceability

Status: **Confirmed** means executed evidence; **Partial** means implemented with a stated verification or design limitation; **Unverified** means the required runtime was unavailable. Tests and measurements refer to this delivery, not hypothetical production capacity.

| Requirement | Implementation | Verification/evidence | Status |
|---|---|---|---|
| End-to-end platform independent of browser | backend/app/pipeline.py; ml/model_server.py | scripts.verify_live actual HTTP/model/receiver chain | Confirmed |
| Required stack and dependency locks | requirements.lock; frontend/package-lock.json | 34 Pytest, 15 Vitest, tsc + Vite build | Confirmed locally; Python3.12 unverified |
| Inspect environment, preserve unrelated work | docs/DEVELOPMENT_CHECKLIST.md | Empty workspace inspected; Python3.10.6/Node25.6.1/npm11.9; no system changes | Confirmed |
| Modular architecture | shared/, ml/, backend/, simulator/, frontend/, webhook_receiver/ | Imported and exercised through integration | Confirmed |
| Ten exact machines and different baselines | shared/profiles.py | Generator tests; live API ten machines; browser table | Confirmed |
| Seven metrics with units | shared/profiles.py; simulator/generator.py | Generator tests; seven live charts/cards | Confirmed |
| Correlated variation, degradation and fourteen scenarios | simulator/generator.py | Parameterized generator tests; live overheating/missing/drift/recovery | Confirmed implementation; all scenarios not separately E2E |
| UTC IDs/timestamps | simulator/generator.py; backend/app/schemas.py | Z/offset parsing regression; timestamp validation | Confirmed |
| Configurable speed, default10 events/s | pipeline.py; settings API | Normal benchmark JSON and settings UI | Confirmed |
| Approximately100k historical records | ml/generate_dataset.py; data/historical.csv | Artifact dataset_size100000; training executed | Confirmed |
| Deterministic seed and recorded failure schedules | ml/generate_dataset.py; data/failure_events.csv | Dataset/label tests | Confirmed |
| Labels from actual subsequent24h failures, censored tail | ml/generate_dataset.py | Independently checked label boundaries; no threshold labels | Confirmed |
| Future/label features excluded | shared/features.py; ml/train_model.py | Causality/equipment isolation tests; feature schema inspection | Confirmed |
| Missing, invalid, malformed, duplicate, out-of-order events | backend/app/schemas.py; pipeline.py | Pytest validation and integration; live missing status | Confirmed |
| Short-gap previous values, medians, missing indicators | shared/features.py; ml/train_model.py | Feature/imputation tests and genuine inference | Confirmed |
| Freshness and quality metrics | pipeline.snapshot; main.py | Browser quality page; missing/status diagnostics; stale/offline tests | Confirmed |
| Rolling mean/std/min/max/rates/load/type/trends | shared/features.py | Feature tests; identical train/live extractor | Confirmed engineering |
| Rolling statistics used by deployed forest | ml/train_model.py feature selection | All-feature candidates failed cadence gate; robust current/missing/type subset selected | Partial: documented model selection tradeoff |
| Warm-up and bounded machine histories | shared/features.py; ml/inference.py | Warm-up and cadence regression tests | Confirmed |
| Random Forest and Dummy baseline | ml/train_model.py | Actual serialized model and evaluation JSON | Confirmed |
| Temporal train/validation/test with24h purges | ml/train_model.py | Split/label tests and metadata boundaries | Confirmed |
| Class imbalance, validation tuning, calibration assessment | ml/train_model.py | Candidate/held-validation results; no calibration selected | Confirmed |
| Accuracy/precision/recall/F1/AUC/PR/Brier/confusion/counts | ml/artifacts/evaluation_metrics.json | Final model evaluation; frontend model page | Confirmed |
| Importance/version/plots/serialization | ml/artifacts/ | Seven required artifact files generated and displayed | Confirmed |
| Dedicated actual inference service, no fallback probabilities | ml/inference.py; ml/model_server.py | Trained inference tests; real HTTP live verification | Confirmed |
| Readiness/latency/failures/batch schemas | ml/model_server.py; backend metrics | Endpoint/tests/benchmark | Confirmed |
| All specified REST endpoints and Swagger | backend/app/main.py | API tests, browser page loads and live scripts | Confirmed implementation; not every route separately browser-tested |
| Pagination/time ranges/CORS/validation | main.py; schemas.py | Validation tests and route inspection; browser history retrieval | Confirmed locally |
| WebSocket snapshots and status/alerts/quality/drift/stats | main.py; useLive.ts | Real reconnect JSON; browser live connection; hook tests | Confirmed |
| Reconnect/backoff/heartbeat/initial recovery/bounded rendering | frontend/src/hooks/useLive.ts; App.tsx | Four hook lifecycle tests; live browser | Confirmed |
| Professional dark theme/responsive/loading/errors | frontend/src/style.css; components | IAB desktop1536x1024, mobile390x844; screenshots; rendering tests | Confirmed reviewed; design deviations documented |
| Overview statistics/priority/risk/health/system status | pages/Overview.tsx | Actual API browser data and screenshot | Confirmed |
| Equipment search/sort/filter/grid/table/details | pages/Equipment.tsx | Vitest selection/filter and IAB navigation | Confirmed |
| Details seven sensors/history/risk/recommendations/context | pages/Equipment.tsx | IAB Hydraulic Press detail and history; genuine data | Confirmed |
| Live monitor filtering/pause/seven charts/event log | pages/Operations.tsx | Vitest pause control; IAB page | Confirmed |
| Analytics rankings/trends/history/threshold/limitations | pages/Analytics.tsx | Browser headings/data and API integration | Confirmed |
| Alert center lifecycle/search/details/delivery/history | pages/Operations.tsx | UI tests; IAB genuine delivered acknowledged alert | Confirmed |
| Model performance full real evaluation/baseline/disclosure | pages/Analytics.tsx | IAB model page; actual artifact keys | Confirmed |
| Quality/system measured diagnostics | pages/Operations.tsx | Live missing/drift; IAB page | Confirmed |
| Settings and all simulation controls | pages/Operations.tsx; settings/scenario API | Vitest settings/scenarios; IAB persisted cooldown save | Confirmed |
| Health boundaries0.4/threshold plus unavailable/stale/maintenance/offline | pipeline.py | Threshold/status regressions and browser actual states | Confirmed |
| Threshold crossing/dedup/cooldown/hysteresis/severity | backend/app/alerts.py | Unit tests; actual alert above0.7 | Confirmed |
| Persistent acknowledgement/resolution; concurrent delivery integrity | alerts.py; database.py; main.py | Lifecycle/restart tests; delayed-delivery concurrent resolution test | Confirmed |
| Genuine separate receiver and tracked HTTP retries | webhook_receiver/main.py; alerts.py | Real localhost receipt plus retry unit test | Confirmed |
| External webhook configuration protection | alerts.validate_webhook | Validation tests; public HTTPS/private/credentials/redirect restrictions | Partial: DNS rebinding requires production egress controls |
| Per-machine statistical drift window/minimum/history | backend/app/drift.py | Unit tests; live drift machine003 and stored records | Confirmed |
| Bounded queues/backpressure/batches/retention/indexes/logging/shutdown | pipeline.py; database.py | Ingestion tests; benchmark; code inspection | Confirmed locally; crash durability limited |
| At least100 events/s attempted and actual metrics | scripts/load_test.py | docs/load-test-110-results.json, all1100 processed | Confirmed short local test |
| SQLite WAL and nine persistent data tables/migrations | backend/app/database.py | Actual DB persistence/restart; schema_migrations version1 | Confirmed |
| CSV exports | main.py; frontend links | API routes and actual persisted records | Confirmed implementation |
| Separate Docker services/init/healthchecks/volumes/nonroot | Dockerfile; docker-compose.yml; frontend/Dockerfile | Static inspection; runtime Docker unavailable | Unverified container execution |
| Complete environment/runbook/start/stop/retrain commands | .env.example; scripts/; docs/RUNBOOK.md | Local launch/restart/retrain executed; docs crosschecked | Confirmed local; Docker procedures unverified |
| Automated unit/integration/frontend suites | backend/tests; ml/tests; frontend/tests | 34Python +15frontend passed | Confirmed |
| Real full workflow/no complete pipeline mock | scripts/verify_live.py | Live JSON records changing risk, new alert, HTTP receipt, ack, recovery | Confirmed |
| Normal/high-rate load measurements | scripts/load_test.py | Normal and110/s JSON, actual queue/latency/error fields | Confirmed |
| Academic demonstration/report/architecture/model/test docs | docs/ | Delivered Markdown and evidence | Confirmed |
| No fabricated probabilities/metrics/benchmarks/delivery | Actual model/JSON/DB/API | Genuine inference and separate receiver correlation | Confirmed |
| Public production readiness | Local unauthenticated demonstration | Auth, durable queue/outbox, real datasets, industrial validation outstanding | Out of scope; disclosed |

See `TEST_REPORT.md` for exact final results and `DESIGN_REVIEW.md` for UI evidence. This matrix explicitly does not upgrade supplied Docker configuration to verified Docker behavior.
