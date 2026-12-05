"""Standalone simulator process used by Docker; backend remains independently operable."""

import asyncio
import os
import httpx
from simulator.generator import SensorSimulator
from shared.profiles import MACHINES


async def run() -> None:
    simulator = SensorSimulator()
    base = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
    async with httpx.AsyncClient(timeout=10) as client:
        while True:
            try:
                status = (await client.get(base + "/api/simulation/status")).json()
                if status.get("running", True):
                    scenarios = {
                        machine["machine_id"]: machine.get("scenario", "normal")
                        for machine in status.get("machines", [])
                    }
                    events = [
                        simulator.generate(machine["machine_id"], scenarios.get(machine["machine_id"], "normal"))
                        for machine in MACHINES
                    ]
                    await client.post(base + "/api/ingestion/events", json={"events": events})
                await asyncio.sleep(1 / max(0.1, float(status.get("speed", 1))))
            except (httpx.HTTPError, ValueError):
                await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(run())
