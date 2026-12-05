"""Measured, paced real-HTTP ingestion benchmark; no simulated inference results."""

import argparse
import asyncio
import json
from pathlib import Path
from time import perf_counter

import httpx
from simulator.generator import SensorSimulator
from shared.profiles import MACHINES


async def run(url: str, rate: int, seconds: int) -> dict:
    generator = SensorSimulator(314)
    async with httpx.AsyncClient(base_url=url, timeout=30) as client:
        simulation = (await client.get("/api/simulation/status")).json()
        await client.post("/api/simulation/stop")
        await asyncio.sleep(2)
        before = (await client.get("/api/system/metrics")).json()
        submitted = accepted = rejected = errors = 0
        started = perf_counter()
        try:
            # Ten events per batch; pace by a monotonic schedule instead of request latency.
            for batch_index in range(rate * seconds // 10):
                events = [generator.generate(m["machine_id"]) for m in MACHINES]
                submitted += len(events)
                response = await client.post("/api/ingestion/events", json=events)
                if response.status_code == 202:
                    body = response.json()
                    accepted += body["accepted"]
                    rejected += len(body["rejected"])
                else:
                    errors += 1
                    rejected += len(events)
                await asyncio.sleep(max(0, (batch_index + 1) * 10 / rate - (perf_counter() - started)))
            submission_seconds = perf_counter() - started
            deadline = perf_counter() + 45
            while perf_counter() < deadline:
                after = (await client.get("/api/system/metrics")).json()
                if after["queue_depth"] == 0 and after["events_processed"] - before["events_processed"] >= accepted:
                    break
                await asyncio.sleep(0.25)
            elapsed = perf_counter() - started
            result = dict(
                target_events_per_second=rate,
                requested_duration_seconds=seconds,
                events_submitted=submitted,
                events_accepted=accepted,
                events_rejected=rejected,
                events_processed=after["events_processed"] - before["events_processed"],
                submission_seconds=submission_seconds,
                drain_elapsed_seconds=elapsed,
                submitted_events_per_second=submitted / submission_seconds,
                processed_events_per_second=(after["events_processed"] - before["events_processed"]) / elapsed,
                http_error_count=errors,
                queue_depth=after["queue_depth"],
                processing_failures=after["processing_failures"] - before["processing_failures"],
                inference_failures=after["inference_failures"] - before["inference_failures"],
                inference_latency_ms=after["inference_latency_ms"],
                processing_latency_ms=after["processing_latency_ms"],
                metrics_after=after,
            )
        finally:
            if simulation["running"]:
                await client.post("/api/simulation/start")
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--rate", type=int, default=100)
    parser.add_argument("--seconds", type=int, default=10)
    parser.add_argument("--output", default="docs/load-test-results.json")
    args = parser.parse_args()
    result = asyncio.run(run(args.url, args.rate, args.seconds))
    Path(args.output).write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
