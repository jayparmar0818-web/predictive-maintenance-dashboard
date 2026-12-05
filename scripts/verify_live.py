"""Real local integration acceptance: model -> alert -> HTTP receiver -> persistence."""

import asyncio
import json
from pathlib import Path
import httpx


async def verify():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=20) as client:
        (await client.get("/api/readiness")).raise_for_status()
        assert len((await client.get("/api/machines")).json()) == 10
        before = (await client.get("/api/system/metrics")).json()
        settings = (await client.get("/api/settings")).json()
        existing = (await client.get("/api/alerts")).json()
        previous_ids = {a["id"] for a in existing}
        for previous in existing:
            if previous["machine_id"] == "MCH-001" and previous["status"] != "resolved":
                await client.post(f"/api/alerts/{previous['id']}/resolve")
        # Disable cooldown for repeatable acceptance; retain the default 0.7 threshold.
        await client.patch("/api/settings", json={"simulation_speed": 10, "cooldown": 0})
        await client.post("/api/simulation/start")
        await client.post("/api/simulation/scenario", json={"machine_id": "MCH-001", "scenario": "normal"})
        await asyncio.sleep(1)
        await client.post("/api/simulation/scenario", json={"machine_id": "MCH-001", "scenario": "overheating"})
        observed = []
        alert = None
        try:
            for _ in range(120):
                await asyncio.sleep(0.5)
                machine = (await client.get("/api/machines/MCH-001")).json()
                observed.append(
                    {"probability": machine["probability"], "temperature": machine["sensors"].get("temperature")}
                )
                alerts = (await client.get("/api/alerts")).json()
                alert = next(
                    (
                        a
                        for a in alerts
                        if a["id"] not in previous_ids
                        and a["machine_id"] == "MCH-001"
                        and a["status"] != "resolved"
                        and a["delivery_status"] == "delivered"
                    ),
                    None,
                )
                if alert:
                    break
            assert alert, "No automatically generated and delivered alert during overheating"
            assert alert["failure_probability"] > alert["threshold"]
            receipts = (await client.get("http://127.0.0.1:8002/deliveries")).json()
            assert any(r["alert_id"] == alert["id"] for r in receipts), "Receiver missing real HTTP receipt"
            result = await client.post(f"/api/alerts/{alert['id']}/acknowledge")
            result.raise_for_status()
            persisted = (await client.get(f"/api/alerts/{alert['id']}")).json()
            assert persisted["status"] == "acknowledged"
            await client.post("/api/simulation/scenario", json={"machine_id": "MCH-001", "scenario": "recovery"})
            await asyncio.sleep(1)
            after = (await client.get("/api/system/metrics")).json()
            assert after["events_processed"] > before["events_processed"]
            result = dict(
                passed=True,
                alert_id=alert["id"],
                alert_probability=alert["failure_probability"],
                model_version=alert["model_version"],
                receiver_confirmed=True,
                acknowledgement_persisted=True,
                recovery_processing=True,
                observed=observed,
            )
            Path("docs/live-verification-results.json").write_text(json.dumps(result, indent=2))
            print(json.dumps(result, indent=2))
        finally:
            await client.post("/api/simulation/reset")
            await client.patch(
                "/api/settings",
                json={"simulation_speed": settings["simulation_speed"], "cooldown": settings["cooldown"]},
            )


if __name__ == "__main__":
    asyncio.run(verify())
