# Predictive Maintenance Dashboard — architecture

```mermaid
flowchart LR
  H[Historical generator] --> CSV[Labeled CSV]
  CSV --> T[Purged temporal training]
  T --> A[Versioned RF artifacts]
  A --> M[Model HTTP service]
  S[Sensor simulator] --> I[Validated ingestion]
  I --> Q[Bounded asyncio queue]
  Q --> P[Batch processing + causal features]
  P --> M
  M --> P
  P --> D[(SQLite WAL)]
  P --> W[WebSocket snapshots]
  W --> F[React dashboard]
  P --> AL[Threshold + hysteresis alerts]
  AL --> WH[HTTP retry worker]
  WH --> R[Persistent webhook receiver]
```

Ownership: `shared/` defines equipment and causal feature logic; `simulator/` generates sensor events without computing predictions; `ml/` generates labels, trains, evaluates and serves the classifier; `backend/app/` handles ingestion, persistence, drift, alert lifecycle and API; `frontend/` displays real API state. The frontend is not required for prediction or alert processing.

The backend is a single writer pipeline. Queues and histories are bounded; SQLite WAL allows overlapping readers and a writer but still has a single-writer bottleneck. Run one backend worker. For multi-site deployment, introduce PostgreSQL, a partitioned Kafka stream keyed by equipment, and independently scaled model workers. Do not use a network filesystem for SQLite WAL.

See [SQLite WAL documentation](https://www.sqlite.org/wal.html) for concurrency behavior. This application is a synthetic academic demonstration, not an industrial safety controller. Unauthenticated management endpoints must remain on a trusted local interface.
