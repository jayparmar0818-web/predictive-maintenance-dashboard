import asyncio
import json
import logging
import os
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
import httpx
from pydantic import ValidationError
from shared.profiles import MACHINES, SENSORS
from simulator.generator import SensorSimulator
from .alerts import AlertManager
from .database import Database, utcnow
from .drift import DriftMonitor
from .schemas import SensorEvent

log = logging.getLogger(__name__)
SCENARIOS = [
    "normal",
    "overheating",
    "vibration",
    "pressure",
    "overload",
    "electrical",
    "lubrication",
    "multiple",
    "missing",
    "drift",
    "spikes",
    "failure",
    "recovery",
    "high_velocity",
]


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class Pipeline:
    def __init__(self, db_path: str | None = None):
        self.db = Database(db_path or os.getenv("DATABASE_PATH", "data/maintenance.db"))
        self.settings = {
            "threshold": 0.7,
            "cooldown": 60,
            "simulation_speed": 1.0,
            "drift_window": 60,
            "drift_min_samples": 30,
        }
        saved = self.db.rows("application_settings", limit=1)
        if saved:
            self.settings.update(saved[0]["settings"])
        self.machines = {}
        for profile in MACHINES:
            machine = {
                "id": profile["machine_id"],
                "machine_id": profile["machine_id"],
                "name": profile["name"],
                "type": profile["equipment_type"],
                "equipment_type": profile["equipment_type"],
                "status": "insufficient_data",
                "probability": None,
                "failure_probability": None,
                "sensors": {},
                "latest_reading": {},
                "last_seen": None,
                "timestamp": None,
                "scenario": "normal",
                "active_alerts": 0,
            }
            saved = self.db.rows("machines", profile["machine_id"], limit=1)
            if saved:
                machine.update(saved[0])
            self.machines[profile["machine_id"]] = machine
        self.queue = asyncio.Queue(maxsize=int(os.getenv("QUEUE_CAPACITY", "5000")))
        self.simulator = SensorSimulator(seed=42)
        self.drift = DriftMonitor()
        self.alerts = AlertManager(self.db, os.getenv("WEBHOOK_URL", "http://127.0.0.1:8002/webhook"))
        self.model_url = os.getenv("MODEL_SERVICE_URL", "http://127.0.0.1:8001")
        self.client = None
        self.tasks, self.delivery_tasks = [], set()
        self.running = os.getenv("SIMULATOR_ENABLED", "true").lower() == "true"
        self.model_available = False
        self.counts = {
            "events_submitted": 0,
            "events_accepted": 0,
            "events_processed": 0,
            "events_rejected": 0,
            "invalid_events": 0,
            "duplicate_events": 0,
            "out_of_order_events": 0,
            "missing_values": 0,
            "processing_failures": 0,
            "inference_failures": 0,
        }
        self.pending_ids = set()
        self.seen = deque(maxlen=20000)
        self.recent = deque(maxlen=10000)
        self.latencies = deque(maxlen=1000)
        self.processing_latencies = deque(maxlen=1000)
        self.started = time.monotonic()
        self.metadata = {}
        self.retention_hours = int(os.getenv("RETENTION_HOURS", "168"))

    async def start(self):
        self.client = httpx.AsyncClient()
        self.tasks = [
            asyncio.create_task(self.process()),
            asyncio.create_task(self.simulate()),
            asyncio.create_task(self.maintenance()),
        ]
        for alert in self.db.rows("alerts", limit=10000):
            if alert["delivery_status"] == "pending":
                self.schedule_delivery(alert)

    async def stop(self):
        self.running = False
        try:
            await asyncio.wait_for(self.queue.join(), 10)
        except asyncio.TimeoutError:
            log.warning("Shutdown queue drain timed out")
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        if self.delivery_tasks:
            await asyncio.gather(*self.delivery_tasks, return_exceptions=True)
        await self.client.aclose()

    def quality(self, kind: str, event: dict, message: str):
        self.db.write(
            "data_quality_events",
            [
                {
                    "id": str(uuid4()),
                    "machine_id": event.get("machine_id"),
                    "timestamp": utcnow(),
                    "kind": kind,
                    "message": message,
                    "event_id": event.get("event_id"),
                }
            ],
        )

    async def ingest(self, payloads: list[dict]) -> dict:
        accepted, rejected = 0, []
        for payload in payloads:
            self.counts["events_submitted"] += 1
            try:
                event = SensorEvent.model_validate(payload).model_dump(mode="json")
                if event["machine_id"] not in self.machines:
                    raise ValueError("Unknown equipment ID")
                event_id = event["event_id"]
                if event_id in self.pending_ids or self.db.exists("sensor_readings", event_id):
                    self.counts["duplicate_events"] += 1
                    raise ValueError("Duplicate event")
                if self.queue.full():
                    raise ValueError("Ingestion queue full; retry with backoff")
                self.pending_ids.add(event_id)
                self.queue.put_nowait((event, time.monotonic()))
                accepted += 1
            except (ValidationError, ValueError) as exc:
                self.counts["invalid_events"] += 1
                self.counts["events_rejected"] += 1
                rejected.append({"event_id": payload.get("event_id"), "error": str(exc)})
                self.quality("rejected", payload, str(exc))
        self.counts["events_accepted"] += accepted
        return {"accepted": accepted, "rejected": rejected, "queue_depth": self.queue.qsize()}

    async def simulate(self):
        while True:
            if self.running and os.getenv("EXTERNAL_SIMULATOR", "false").lower() != "true":
                events = [
                    self.simulator.generate(mid, scenario=machine["scenario"]) for mid, machine in self.machines.items()
                ]
                await self.ingest(events)
            await asyncio.sleep(1 / self.settings["simulation_speed"])

    def schedule_delivery(self, alert):
        task = asyncio.create_task(self.alerts.deliver(self.client, alert))
        self.delivery_tasks.add(task)
        task.add_done_callback(self.delivery_tasks.discard)

    async def process(self):
        while True:
            batch = [await self.queue.get()]
            await asyncio.sleep(0.025)
            while len(batch) < 100 and not self.queue.empty():
                batch.append(self.queue.get_nowait())
            try:
                await self.process_batch(batch)
            except Exception:
                log.exception(json.dumps({"event": "batch_failed", "size": len(batch)}))
                self.counts["processing_failures"] += len(batch)
            finally:
                for event, _ in batch:
                    self.pending_ids.discard(event["event_id"])
                    self.queue.task_done()

    async def process_batch(self, batch):
        valid = []
        latest = {mid: m["timestamp"] for mid, m in self.machines.items()}
        for event, queued_at in batch:
            mid = event["machine_id"]
            if latest[mid] and parse_timestamp(event["timestamp"]) <= parse_timestamp(latest[mid]):
                self.counts["out_of_order_events"] += 1
                self.quality("out_of_order", event, "Older/equal timestamp excluded from causal inference")
                continue
            latest[mid] = event["timestamp"]
            valid.append((event, queued_at))
        if not valid:
            return
        predictions = []
        try:
            response = await self.client.post(
                self.model_url + "/predict", json={"events": [x[0] for x in valid]}, timeout=15
            )
            response.raise_for_status()
            predictions = response.json()["predictions"]
            if len(predictions) != len(valid):
                raise ValueError("Model response cardinality mismatch")
            self.model_available = True
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            self.model_available = False
            self.counts["inference_failures"] += len(valid)
            log.warning(json.dumps({"event": "inference_unavailable", "error": str(exc)}))
            predictions = [{"probability": None, "model_version": None, "error": "Model unavailable"} for _ in valid]
        readings, records, machines = [], [], []
        now = time.monotonic()
        for (event, queued_at), prediction in zip(valid, predictions):
            mid = event["machine_id"]
            machine = self.machines[mid]
            sensors = {s: event.get(s) for s in SENSORS}
            missing = sum(v is None for v in sensors.values())
            self.counts["missing_values"] += missing
            if missing:
                self.quality("missing", event, f"{missing} missing sensor values; model applies causal imputation")
            probability = prediction.get("probability")
            warmup = prediction.get("warmup", False)
            status = (
                "model_unavailable"
                if probability is None
                else "insufficient_data"
                if warmup
                else "critical"
                if probability > self.settings["threshold"]
                else "warning"
                if probability >= 0.4
                else "healthy"
            )
            if missing:
                status = "insufficient_data"
            machine.update(
                sensors=sensors,
                latest_reading={**event},
                last_seen=event["timestamp"],
                timestamp=event["timestamp"],
                probability=probability,
                failure_probability=probability,
                status=status,
                model_version=prediction.get("model_version"),
                data_quality="missing" if missing else "valid",
                warmup=warmup,
            )
            reading = {**event, "id": event["event_id"], "probability": probability, "failure_probability": probability}
            readings.append(reading)
            records.append(
                {
                    "id": str(uuid4()),
                    "machine_id": mid,
                    "timestamp": event["timestamp"],
                    **prediction,
                    "failure_probability": probability,
                }
            )
            machines.append(dict(machine))
            drift = self.drift.observe(
                event,
                self.metadata.get("reference_distributions", {}),
                self.settings["drift_window"],
                self.settings["drift_min_samples"],
            )
            self.db.write("sensor_drift_events", drift)
            if probability is not None and not warmup and missing < len(SENSORS):
                alert = self.alerts.consider(
                    machine, probability, self.settings, prediction.get("model_version", "unknown"), now
                )
                if alert:
                    self.schedule_delivery(alert)
            if prediction.get("inference_latency_ms") is not None:
                self.latencies.append(prediction["inference_latency_ms"])
            self.processing_latencies.append((time.monotonic() - queued_at) * 1000)
            self.counts["events_processed"] += 1
            self.recent.append(time.monotonic())
        self.db.write("sensor_readings", readings)
        self.db.write("predictions", records)
        self.db.write("machines", machines)

    async def maintenance(self):
        while True:
            try:
                response = await self.client.get(self.model_url + "/metadata", timeout=3)
                if response.is_success:
                    self.metadata = response.json()
                    self.db.write("model_metadata", [{"id": "current", "timestamp": utcnow(), **self.metadata}])
                self.db.prune((datetime.now(timezone.utc) - timedelta(hours=self.retention_hours)).isoformat())
            except (httpx.HTTPError, ValueError):
                pass
            await asyncio.sleep(30)

    def metrics(self):
        now = time.monotonic()
        throughput = sum(t >= now - 5 for t in self.recent) / min(5, max(now - self.started, 0.001))
        alerts = self.db.rows("alerts", limit=10000)
        return {
            **self.counts,
            "throughput": round(throughput, 2),
            "events_per_second": round(throughput, 2),
            "queue_depth": self.queue.qsize(),
            "queue_capacity": self.queue.maxsize,
            "inference_latency_ms": sum(self.latencies) / max(len(self.latencies), 1),
            "processing_latency_ms": sum(self.processing_latencies) / max(len(self.processing_latencies), 1),
            "missing_rate": self.counts["missing_values"] / max(self.counts["events_processed"] * len(SENSORS), 1),
            "model_available": self.model_available,
            "database_status": "connected",
            "active_alerts": sum(a["status"] != "resolved" for a in alerts),
            "webhook_delivered": sum(a["delivery_status"] == "delivered" for a in alerts),
            "webhook_failed": sum(a["delivery_status"] == "failed" for a in alerts),
            "uptime_seconds": now - self.started,
        }

    def snapshot(self):
        alerts = self.db.rows("alerts", limit=200)
        machines = []
        for machine in self.machines.values():
            value = dict(machine)
            age = (
                (datetime.now(timezone.utc) - parse_timestamp(machine["timestamp"])).total_seconds()
                if machine["timestamp"]
                else None
            )
            value["data_age_seconds"] = age
            value["data_freshness"] = "missing" if age is None else "stale" if age > 15 else "live"
            value["operational_status"] = (
                "maintenance"
                if value["scenario"] == "recovery"
                else "failed"
                if value["scenario"] == "failure"
                else "running"
            )
            if value["operational_status"] == "maintenance":
                value["status"] = "maintenance"
            if age is not None and age > 60:
                value["status"] = "offline"
                value["data_freshness"] = "offline"
            elif age is not None and age > 15:
                value["status"] = "stale_sensor_data"
            value["active_alerts"] = sum(
                a["machine_id"] == value["machine_id"] and a["status"] != "resolved" for a in alerts
            )
            machines.append(value)
        return {
            "type": "snapshot",
            "timestamp": utcnow(),
            "machines": machines,
            "alerts": alerts,
            "metrics": self.metrics(),
            "settings": self.settings,
            "drift": self.db.rows("sensor_drift_events", limit=100),
            "data_quality": {
                **self.metrics(),
                "events": self.db.rows("data_quality_events", limit=100),
                "stale_equipment": [m["machine_id"] for m in machines if m["data_freshness"] != "live"],
            },
        }
