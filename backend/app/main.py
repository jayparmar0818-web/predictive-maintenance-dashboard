"""Demonstration-only management API. Add authentication before public exposure."""

import asyncio
import csv
import io
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import Body, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from .database import utcnow
from .pipeline import Pipeline, SCENARIOS
from .schemas import Scenario, SettingsPatch

logging.basicConfig(level=logging.INFO, format="%(message)s")
ARTIFACTS = Path(os.getenv("ARTIFACT_DIR", "ml/artifacts"))


def create_app(db_path: str | None = None):
    pipeline = Pipeline(db_path)

    @asynccontextmanager
    async def lifespan(app):
        await pipeline.start()
        yield
        await pipeline.stop()

    app = FastAPI(
        title="Predictive Maintenance API",
        version="1.0.0",
        lifespan=lifespan,
        description="Synthetic industrial demonstration. Management endpoints require authentication before public deployment.",
    )
    app.state.pipeline = pipeline
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
        ).split(","),
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type"],
    )

    def machine(mid):
        if mid not in pipeline.machines:
            raise HTTPException(404, "Unknown equipment")
        return next(m for m in pipeline.snapshot()["machines"] if m["machine_id"] == mid)

    def alert(aid):
        result = next((a for a in pipeline.db.rows("alerts", limit=10000) if a["id"] == aid), None)
        if not result:
            raise HTTPException(404, "Alert not found")
        return result

    def artifact(name):
        path = ARTIFACTS / name
        if not path.exists():
            raise HTTPException(503, "Model artifact unavailable; train the model first")
        return json.loads(path.read_text())

    def time_range(since, until):
        values = []
        for value in [since, until]:
            if value is None:
                values.append(None)
                continue
            try:
                date = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if date.tzinfo is None:
                    raise ValueError("timezone required")
                values.append(date.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"))
            except ValueError:
                raise HTTPException(422, "Historical query timestamps require ISO-8601 with timezone")
        if values[0] and values[1] and values[0] > values[1]:
            raise HTTPException(422, "since cannot exceed until")
        return values

    @app.get("/api/health")
    def health():
        return {"status": "ok", "timestamp": utcnow(), "environment": "simulation"}

    @app.get("/api/readiness")
    async def readiness():
        try:
            response = await pipeline.client.get(pipeline.model_url + "/readiness", timeout=2)
            response.raise_for_status()
        except Exception:
            raise HTTPException(503, "Model service unavailable")
        return {"ready": True, "database": "connected", "model": response.json()}

    @app.get("/api/snapshot")
    def snapshot():
        return pipeline.snapshot()

    @app.get("/api/system/metrics")
    def metrics():
        return pipeline.metrics()

    @app.get("/api/machines")
    def machines():
        return pipeline.snapshot()["machines"]

    @app.get("/api/machines/{machine_id}")
    def details(machine_id: str):
        return machine(machine_id)

    @app.get("/api/machines/{machine_id}/sensors")
    def sensors(machine_id: str):
        value = machine(machine_id)
        return {"machine_id": machine_id, "timestamp": value["timestamp"], **value["sensors"]}

    @app.get("/api/machines/{machine_id}/history")
    def history(
        machine_id: str,
        limit: int = Query(200, ge=1, le=5000),
        offset: int = Query(0, ge=0),
        since: str | None = None,
        until: str | None = None,
        hours: float | None = Query(None, gt=0, le=168),
    ):
        machine(machine_id)
        if hours and not since:
            since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        since, until = time_range(since, until)
        return pipeline.db.rows("sensor_readings", machine_id, limit, offset, since, until)[::-1]

    @app.get("/api/machines/{machine_id}/prediction")
    def prediction(machine_id: str):
        value = machine(machine_id)
        return {
            "machine_id": machine_id,
            "probability": value["probability"],
            "failure_probability": value["probability"],
            "model_version": value.get("model_version"),
            "timestamp": value["timestamp"],
            "status": value["status"],
        }

    @app.get("/api/machines/{machine_id}/predictions")
    def predictions(
        machine_id: str,
        limit: int = Query(200, ge=1, le=5000),
        offset: int = Query(0, ge=0),
        since: str | None = None,
        until: str | None = None,
    ):
        machine(machine_id)
        since, until = time_range(since, until)
        return pipeline.db.rows("predictions", machine_id, limit, offset, since, until)[::-1]

    @app.get("/api/alerts")
    def alerts(
        limit: int = Query(200, ge=1, le=5000),
        offset: int = Query(0, ge=0),
        status: str | None = None,
        machine_id: str | None = None,
    ):
        values = pipeline.db.rows("alerts", machine_id, limit, offset)
        return [a for a in values if not status or a["status"] == status]

    @app.get("/api/alerts/{alert_id}")
    def alert_details(alert_id: str):
        value = alert(alert_id)
        value["delivery_attempts"] = [
            a for a in pipeline.db.rows("alert_delivery_attempts", limit=10000) if a["alert_id"] == alert_id
        ]
        return value

    @app.post("/api/alerts/{alert_id}/acknowledge")
    def acknowledge(alert_id: str):
        value = alert(alert_id)
        if value["status"] != "resolved":
            pipeline.db.update_lifecycle(alert_id, "acknowledged", "acknowledged_at")
        return alert(alert_id)

    @app.post("/api/alerts/{alert_id}/resolve")
    def resolve(alert_id: str):
        alert(alert_id)
        pipeline.db.update_lifecycle(alert_id, "resolved", "resolved_at")
        return alert(alert_id)

    @app.get("/api/model/metrics")
    def model_metrics():
        return artifact("evaluation_metrics.json")

    @app.get("/api/model/metadata")
    def metadata():
        return artifact("model_metadata.json")

    @app.get("/api/model/feature-importance")
    def importance():
        return artifact("feature_importance.json")

    @app.get("/api/model/charts/{name}")
    def chart(name: str):
        if name not in ["confusion_matrix.png", "roc_curve.png", "precision_recall_curve.png"]:
            raise HTTPException(404)
        path = ARTIFACTS / name
        if not path.exists():
            raise HTTPException(503)
        return FileResponse(path)

    @app.get("/api/data-quality")
    def quality():
        return pipeline.snapshot()["data_quality"]

    @app.get("/api/drift")
    def drift(limit: int = Query(200, ge=1, le=5000), offset: int = Query(0, ge=0)):
        return pipeline.db.rows("sensor_drift_events", limit=limit, offset=offset)

    @app.get("/api/settings")
    def settings():
        return pipeline.settings

    @app.patch("/api/settings")
    def patch_settings(patch: SettingsPatch):
        value = {**pipeline.settings, **patch.model_dump(exclude_none=True)}
        if value["drift_min_samples"] > value["drift_window"]:
            raise HTTPException(422, "Minimum drift samples cannot exceed observation window")
        pipeline.settings = value
        pipeline.db.write("application_settings", [{"id": "current", "timestamp": utcnow(), "settings": value}])
        return value

    @app.get("/api/simulation/status")
    def simulation():
        return {
            "running": pipeline.running,
            "speed": pipeline.settings["simulation_speed"],
            "scenarios": SCENARIOS,
            "environment": "simulation",
            "machines": [
                {"machine_id": m["machine_id"], "scenario": m["scenario"]} for m in pipeline.machines.values()
            ],
        }

    @app.post("/api/simulation/start")
    def start():
        pipeline.running = True
        return simulation()

    @app.post("/api/simulation/stop")
    def stop():
        pipeline.running = False
        return simulation()

    @app.post("/api/simulation/scenario")
    def scenario(value: Scenario):
        machine(value.machine_id)
        if value.scenario not in SCENARIOS:
            raise HTTPException(422, "Unknown scenario")
        pipeline.machines[value.machine_id]["scenario"] = value.scenario
        if value.scenario == "high_velocity":
            pipeline.settings["simulation_speed"] = 10
        pipeline.db.write("machines", [pipeline.machines[value.machine_id]])
        return machine(value.machine_id)

    @app.post("/api/simulation/reset")
    def reset():
        for value in pipeline.machines.values():
            value["scenario"] = "normal"
        pipeline.simulator.steps.clear()
        pipeline.settings["simulation_speed"] = 1
        pipeline.running = True
        pipeline.db.write("machines", list(pipeline.machines.values()))
        return simulation()

    @app.post("/api/ingestion/events", status_code=202)
    async def ingestion(payload: dict | list = Body(...)):
        events = payload.get("events", [payload]) if isinstance(payload, dict) else payload
        if not isinstance(events, list) or len(events) > 1000 or any(not isinstance(e, dict) for e in events):
            raise HTTPException(422, "Expected at most 1000 event objects")
        result = await pipeline.ingest(events)
        if result["accepted"] == 0 and result["rejected"]:
            raise HTTPException(429 if pipeline.queue.full() else 422, detail=result)
        return result

    def export(table, machine_id, since, until):
        since, until = time_range(since, until)
        rows = pipeline.db.rows(table, machine_id, 100000, 0, since, until)
        output = io.StringIO()
        if rows:
            fields = list(dict.fromkeys(key for row in rows for key in row))
            writer = csv.DictWriter(output, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        return Response(
            output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{table}.csv"'},
        )

    @app.get("/api/reports/sensors")
    def sensor_export(machine_id: str | None = None, since: str | None = None, until: str | None = None):
        return export("sensor_readings", machine_id, since, until)

    @app.get("/api/reports/alerts")
    def alert_export(machine_id: str | None = None, since: str | None = None, until: str | None = None):
        return export("alerts", machine_id, since, until)

    @app.websocket("/ws/live")
    async def live(websocket: WebSocket):
        origin = websocket.headers.get("origin")
        allowed = os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin and origin not in allowed:
            await websocket.close(code=1008)
            return
        await websocket.accept()
        try:
            while True:
                # One snapshot in flight bounds each client's buffer. Timestamp is heartbeat.
                await asyncio.wait_for(websocket.send_json(pipeline.snapshot()), timeout=5)
                try:
                    message = await asyncio.wait_for(websocket.receive_text(), timeout=1)
                    if message == "ping":
                        await websocket.send_json({"type": "pong", "timestamp": utcnow()})
                    await asyncio.sleep(0.1)
                except asyncio.TimeoutError:
                    pass
        except (WebSocketDisconnect, RuntimeError, asyncio.TimeoutError):
            pass

    return app


app = create_app()
