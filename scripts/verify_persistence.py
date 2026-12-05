"""Run after restarting services to verify the earlier real acceptance record survived."""

import json
from pathlib import Path
import httpx


def verify() -> None:
    evidence = json.loads(Path("docs/live-verification-results.json").read_text())
    with httpx.Client(timeout=10) as client:
        alert = client.get(f"http://127.0.0.1:8000/api/alerts/{evidence['alert_id']}").json()
        receipts = client.get("http://127.0.0.1:8002/deliveries").json()
        settings = client.get("http://127.0.0.1:8000/api/settings").json()
        history = client.get("http://127.0.0.1:8000/api/machines/MCH-001/history").json()
        assert alert["status"] == "acknowledged"
        assert alert["delivery_status"] == "delivered"
        assert any(row["alert_id"] == evidence["alert_id"] for row in receipts)
        assert history and settings["threshold"] == 0.7
        result = dict(
            passed=True,
            alert_id=alert["id"],
            status=alert["status"],
            delivery_status=alert["delivery_status"],
            receiver_receipt=True,
            persisted_sensor_history=True,
            threshold=settings["threshold"],
        )
        Path("docs/persistence-verification-results.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    verify()
