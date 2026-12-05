# Demonstration guide

1. Explain the problem: unplanned industrial outages can be expensive; sensor trends and failure estimates help prioritize inspection.
2. Open `ARCHITECTURE.md`. Trace historical data to training, and live sensors to ingestion, model, database, WebSocket and webhook.
3. Run `scripts\start-local.ps1`, then open http://127.0.0.1:3000. Point out the synthetic environment notice.
4. Show all ten machines in Equipment. Search for Hydraulic Press, switch grid/table and open details.
5. Explain temperature, vibration, pressure, RPM, voltage, current and lubrication, with their units. Observe timestamps and live charts.
6. Open Model performance. Explain the Random Forest, untouched temporal test set, baseline, precision, recall, false negatives and probability limitations. Metrics come from saved evaluation, not hand-entered constants.
7. In Settings select MCH-001 and overheating. Set simulation speed to 10, save, and apply the scenario. This accelerates sensor generation only; it does not override probabilities.
8. Watch temperature/current and the actual model risk change. An alert is generated when risk exceeds 70%; probability need not rise monotonically.
9. Open Alert center, inspect the alert and genuine delivery attempts. Check http://127.0.0.1:8002/deliveries for its matching alert ID.
10. Acknowledge the alert, reload the page and verify the status remains acknowledged. Resolve it when inspection is complete. Acknowledgement is not maintenance and does not lower risk.
11. Restore health or reset scenarios. Sensor conditions recover; historical records remain. Continue observing ingestion.
12. Select MCH-002, apply missing data. Observe missing values and insufficient-data status rather than a false healthy state.
13. Select MCH-003, apply drift. At least 30 observations are needed by default. Open Data quality and inspect affected sensor, score and timestamp. Drift indicates distribution change, not a proven failure.
14. Use high velocity, or run `python -m scripts.load_test --rate 110 --seconds 10` with the project interpreter. Show measured accepted/processed rates, queue depth and latency; quote the recorded run rather than claiming unlimited throughput.
15. Explain the supplied Docker services and persistent volumes. State that Docker execution was not verified on this workstation.
16. Reset scenarios and return simulation speed to 1. Discuss synthetic data, finite history, missed failures, sampling cadence, SQLite concurrency and production authentication requirements.

For a repeatable automated real-services acceptance run, execute `.\.venv\Scripts\python.exe -m scripts.verify_live` while services are running. It verifies the model-to-alert-to-receiver chain and acknowledgement. Run `.\.venv\Scripts\python.exe -m scripts.verify_diagnostics` separately to verify missing data, drift and WebSocket reconnection. Do not run these concurrently with a benchmark: they change the same simulator.

If an earlier active/acknowledged MCH-001 alert exists, resolve it before demonstrating a new threshold crossing. Hysteresis also requires the risk to recover below threshold minus 0.1 before another crossing; cooldown defaults to 60 seconds. Do not lower the threshold merely to imply a model succeeded.
