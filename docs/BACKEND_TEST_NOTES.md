# Backend verification notes

Command executed from the project root:

```powershell
.venv\Scripts\python.exe -m pytest backend/tests -q
```

Latest result: **15 passed**, two dependency deprecation warnings, **7.22seconds**. This command was executed with local networking permission because the managed Windows sandbox otherwise blocked Python's asyncio socketpair before FastAPI TestClient startup. No system/network settings were changed.

Additional regressions cover resolution while a real async delivery operation is in flight, preservation of acknowledgment/resolution timestamps, successful delivery state, and maintenance/failed operational state plus stale/offline age classification. Delivery and lifecycle writes update their own JSON fields atomically, avoiding lost updates across API and delivery workers.

Coverage exercised: impossible sensor values and naive timestamps; null sensor preservation; three invalid settings cases; SQLite restart persistence; exact alert threshold, duplicate suppression, cooldown/hysteresis; rejection of unsafe webhook destinations; drift minimum sample requirement; ten-machine API, settings persistence, machine404, scenario controls, persisted acknowledgment/resolution, WebSocket initial snapshot; duplicate/unknown event rejection; retry attempt records and successful second delivery using an HTTP transport boundary double; genuine trained classifier through model ASGI service into persisted predictions; Z timestamp handling and exclusion of out-of-order observations.

The classifier integration uses the actual trained artifact and real SQLite, not random predictions. The retry test uses MockTransport to deterministically prove failure/recovery branches; it is **not** proof of real socket webhook delivery. The separate end-to-end runtime check and receiver receipts provide that evidence. Runtime/load reports maintained by the coordinating agent are the source of actual network, throughput and complete workflow results.

A persistence defect for selecting a scenario before the first sensor reading was reproduced and fixed (null raw observation timestamp is preserved in payload, database indexing timestamp uses current UTC). A Python3.10 parsing defect for Pydantic's `Z` suffix was fixed and covered by genuine inference/persistence integration. WebSocket receive handling was added so disconnects are consumed rather than leaving a send-only loop alive.

Known limits: administrative endpoints are localhost demonstration controls without authentication; runtime counters and hysteresis re-arm state reset on process restart; active persisted alerts still suppress duplicates. SQLAlchemy uses a compact generic JSON record schema with explicit indexed UTC fields and schema_migrations version1. Model service is stateful and should run one worker. Full Docker runtime verification requires an installed Docker engine. Synthetic measurements and predictions are academic evidence, not certified safety signals.
