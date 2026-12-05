"""Real HTTP/WebSocket checks of missing-data state, drift and stream recovery."""

import asyncio
import json
from pathlib import Path
import httpx
import websockets


async def verify():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=20) as client:
        settings = (await client.get("/api/settings")).json()
        await client.patch("/api/settings", json={"simulation_speed": 10})
        try:
            await client.post("/api/simulation/scenario", json={"machine_id": "MCH-002", "scenario": "missing"})
            await client.post("/api/simulation/scenario", json={"machine_id": "MCH-003", "scenario": "drift"})
            for _ in range(40):
                await asyncio.sleep(0.5)
                missing = (await client.get("/api/machines/MCH-002")).json()
                drift = (await client.get("/api/drift")).json()
                warnings = drift if isinstance(drift, list) else drift.get("events", [])
                if missing["status"] == "insufficient_data" and any(d["machine_id"] == "MCH-003" for d in warnings):
                    break
            assert missing["status"] == "insufficient_data", missing
            assert any(d["machine_id"] == "MCH-003" for d in warnings), drift
            snapshots = []
            for _ in range(2):
                async with websockets.connect("ws://127.0.0.1:8000/ws/live", origin="http://127.0.0.1:3000") as socket:
                    message = json.loads(await asyncio.wait_for(socket.recv(), 5))
                    assert len(message["machines"]) == 10
                    snapshots.append(message["timestamp"])
            result = dict(
                passed=True,
                missing_status=missing["status"],
                missing_quality=missing.get("data_quality"),
                drift_events=len(warnings),
                websocket_snapshots=snapshots,
                reconnect_snapshot_verified=True,
            )
            Path("docs/diagnostics-verification-results.json").write_text(json.dumps(result, indent=2))
            print(json.dumps(result, indent=2))
        finally:
            await client.post("/api/simulation/reset")
            await client.patch("/api/settings", json={"simulation_speed": settings["simulation_speed"]})


if __name__ == "__main__":
    asyncio.run(verify())
