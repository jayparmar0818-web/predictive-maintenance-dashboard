import asyncio
import time
from datetime import datetime, timedelta, timezone
import httpx
import pytest
from fastapi.testclient import TestClient
from backend.app.alerts import AlertManager, validate_webhook
from backend.app.database import Database
from backend.app.drift import DriftMonitor
from backend.app.main import create_app
from backend.app.pipeline import Pipeline
from backend.app.schemas import SensorEvent, SettingsPatch
from simulator.generator import SensorSimulator


def test_schema_rejects_impossible_and_naive_times():
    event = SensorSimulator().generate("MCH-001")
    event["temperature"] = -300
    with pytest.raises(ValueError):
        SensorEvent.model_validate(event)
    event["temperature"] = None
    event["timestamp"] = "2026-01-01T00:00:00"
    with pytest.raises(ValueError):
        SensorEvent.model_validate(event)


def test_missing_data_stays_missing():
    event = SensorSimulator().generate("MCH-001")
    event["temperature"] = None
    assert SensorEvent.model_validate(event).temperature is None


@pytest.mark.parametrize("patch", [{"threshold": 0.3}, {"simulation_speed": 0}, {"cooldown": -1}])
def test_invalid_settings(patch):
    with pytest.raises(ValueError):
        SettingsPatch.model_validate(patch)


def test_database_persistence(tmp_path):
    path = str(tmp_path / "db.sqlite")
    Database(path).write("alerts", [{"id": "a", "timestamp": "2026-01-01", "status": "active"}])
    assert Database(path).rows("alerts")[0]["status"] == "active"


def test_alert_threshold_cooldown_hysteresis(tmp_path):
    db = Database(str(tmp_path / "db.sqlite"))
    manager = AlertManager(db, "http://127.0.0.1:8002/webhook")
    machine = {"machine_id": "MCH-001", "name": "Press"}
    settings = {"threshold": 0.7, "cooldown": 60}
    assert manager.consider(machine, 0.7, settings, "v1", 0) is None
    alert = manager.consider(machine, 0.8, settings, "v1", 1)
    assert alert and manager.consider(machine, 0.9, settings, "v1", 2) is None
    alert["status"] = "resolved"
    db.write("alerts", [alert])
    assert manager.consider(machine, 0.9, settings, "v1", 100) is None
    manager.consider(machine, 0.2, settings, "v1", 101)
    assert manager.consider(machine, 0.9, settings, "v1", 102)


def test_webhook_destination_validation():
    assert validate_webhook("http://127.0.0.1:8002/webhook")
    for url in ["http://169.254.169.254/latest", "https://127.0.0.1/private", "https://user:secret@example.com/hook"]:
        with pytest.raises(ValueError):
            validate_webhook(url)


def test_drift_minimum_samples():
    monitor = DriftMonitor()
    ref = {"MCH-001": {"temperature": {"mean": 60, "std": 5}}}
    event = {"machine_id": "MCH-001", "temperature": 100}
    for _ in range(9):
        assert monitor.observe(event, ref, 20, 10) == []
    assert monitor.observe(event, ref, 20, 10)[0]["sensor"] == "temperature"


def test_api_settings_alert_actions_and_websocket(tmp_path, monkeypatch):
    monkeypatch.setenv("SIMULATOR_ENABLED", "false")
    app = create_app(str(tmp_path / "db.sqlite"))
    with TestClient(app) as client:
        assert len(client.get("/api/machines").json()) == 10
        assert client.patch("/api/settings", json={"threshold": 0.8}).json()["threshold"] == 0.8
        assert client.patch("/api/settings", json={"threshold": 0.2}).status_code == 422
        assert client.get("/api/machines/MCH-999").status_code == 404
        assert (
            client.post("/api/simulation/scenario", json={"machine_id": "MCH-001", "scenario": "multiple"}).json()[
                "scenario"
            ]
            == "multiple"
        )
        app.state.pipeline.db.write(
            "alerts",
            [
                {
                    "id": "a",
                    "machine_id": "MCH-001",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "status": "active",
                    "delivery_status": "pending",
                }
            ],
        )
        assert client.post("/api/alerts/a/acknowledge").json()["status"] == "acknowledged"
        assert client.post("/api/alerts/a/resolve").json()["status"] == "resolved"
        with client.websocket_connect("/ws/live") as ws:
            assert len(ws.receive_json()["machines"]) == 10
    with TestClient(create_app(str(tmp_path / "db.sqlite"))) as client:
        assert client.get("/api/settings").json()["threshold"] == 0.8
        assert client.get("/api/alerts/a").json()["status"] == "resolved"


def test_ingestion_duplicate_and_unknown(tmp_path):
    async def run():
        pipeline = Pipeline(str(tmp_path / "db.sqlite"))
        event = SensorSimulator().generate("MCH-001")
        assert (await pipeline.ingest([event]))["accepted"] == 1
        assert (await pipeline.ingest([event]))["accepted"] == 0
        event = {**event, "event_id": "new", "machine_id": "MCH-999"}
        assert (await pipeline.ingest([event]))["accepted"] == 0
        assert pipeline.counts["duplicate_events"] == 1

    asyncio.run(run())


def test_retry_delivery_attempts(tmp_path):
    async def run():
        db = Database(str(tmp_path / "db.sqlite"))
        manager = AlertManager(db, "http://127.0.0.1:8002/webhook")
        calls = []

        def receiver(request):
            calls.append(request)
            return httpx.Response(500 if len(calls) == 1 else 200)

        alert = {"id": "a", "machine_id": "MCH-001", "timestamp": datetime.now(timezone.utc).isoformat(), "attempts": 0}
        async with httpx.AsyncClient(transport=httpx.MockTransport(receiver)) as client:
            await manager.deliver(client, alert)
        assert len(calls) == 2
        assert db.rows("alerts")[0]["delivery_status"] == "delivered"
        assert len(db.rows("alert_delivery_attempts")) == 2

    asyncio.run(run())


def test_model_service_to_prediction_persistence_and_out_of_order(tmp_path):
    """Exercise trained classifier through ASGI, causal pipeline and real SQLite."""

    async def run():
        import ml.model_server as service
        from ml.inference import Predictor

        service.predictor = Predictor()
        assert service.predictor.ready
        pipeline = Pipeline(str(tmp_path / "db.sqlite"))
        simulator = SensorSimulator()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=service.app), base_url="http://model") as client:
            pipeline.client = client
            pipeline.model_url = "http://model"
            beginning = datetime.now(timezone.utc) - timedelta(seconds=10)
            for i in range(4):
                event = simulator.generate("MCH-001")
                event["timestamp"] = (beginning + timedelta(seconds=i)).isoformat().replace("+00:00", "Z")
                await pipeline.process_batch([(event, time.monotonic())])
            machine = pipeline.snapshot()["machines"][0]
            assert machine["probability"] is not None
            assert 0 <= machine["probability"] <= 1
            assert len(pipeline.db.rows("predictions")) == 4
            stale = simulator.generate("MCH-001")
            stale["timestamp"] = beginning.isoformat().replace("+00:00", "Z")
            await pipeline.process_batch([(stale, time.monotonic())])
            assert pipeline.counts["out_of_order_events"] == 1
            assert len(pipeline.db.rows("predictions")) == 4

    asyncio.run(run())


def test_delivery_preserves_concurrent_resolution(tmp_path):
    async def run():
        db = Database(str(tmp_path / "db.sqlite"))
        manager = AlertManager(db, "http://127.0.0.1:8002/webhook")
        alert = {
            "id": "a",
            "machine_id": "MCH-001",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "attempts": 0,
            "status": "active",
            "delivery_status": "pending",
        }
        db.write("alerts", [alert])
        entered, release = asyncio.Event(), asyncio.Event()

        async def receiver(request):
            entered.set()
            await release.wait()
            return httpx.Response(200)

        async with httpx.AsyncClient(transport=httpx.MockTransport(receiver)) as client:
            task = asyncio.create_task(manager.deliver(client, dict(alert)))
            await entered.wait()
            db.write(
                "alerts",
                [
                    {
                        **alert,
                        "status": "resolved",
                        "acknowledged_at": "2026-12-05T10:00:00Z",
                        "resolved_at": "2026-12-05T10:01:00Z",
                    }
                ],
            )
            release.set()
            await task
        stored = db.rows("alerts")[0]
        assert stored["status"] == "resolved"
        assert stored["resolved_at"] == "2026-12-05T10:01:00Z"
        assert stored["delivery_status"] == "delivered"

    asyncio.run(run())


def test_operational_status_and_stale_offline(tmp_path):
    pipeline = Pipeline(str(tmp_path / "db.sqlite"))
    machine = pipeline.machines["MCH-001"]
    machine.update(scenario="recovery", timestamp=datetime.now(timezone.utc).isoformat())
    assert pipeline.snapshot()["machines"][0]["status"] == "maintenance"
    machine.update(scenario="failure", timestamp=(datetime.now(timezone.utc) - timedelta(seconds=20)).isoformat())
    value = pipeline.snapshot()["machines"][0]
    assert value["operational_status"] == "failed"
    assert value["status"] == "stale_sensor_data"
    machine["timestamp"] = (datetime.now(timezone.utc) - timedelta(seconds=70)).isoformat()
    assert pipeline.snapshot()["machines"][0]["status"] == "offline"
