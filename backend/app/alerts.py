import asyncio
import ipaddress
import socket
from urllib.parse import urlparse
from uuid import uuid4
import httpx
from .database import utcnow


def validate_webhook(url: str) -> str:
    """Permit the bundled receiver or public HTTPS, reject credentials/private targets."""
    parsed = urlparse(url)
    if parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Webhook credentials/fragments are forbidden")
    if (
        parsed.hostname in {"127.0.0.1", "localhost", "webhook"}
        and parsed.scheme == "http"
        and parsed.port == 8002
        and parsed.path == "/webhook"
    ):
        return url
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("External webhook must use HTTPS")
    for address in socket.getaddrinfo(parsed.hostname, parsed.port or 443):
        if not ipaddress.ip_address(address[4][0]).is_global:
            raise ValueError("External webhook must resolve to public addresses")
    return url


class AlertManager:
    def __init__(self, db, webhook: str):
        self.db, self.webhook = db, validate_webhook(webhook)
        self.armed, self.last_trigger = {}, {}

    def consider(self, machine: dict, probability: float, settings: dict, version: str, now: float) -> dict | None:
        mid, threshold = machine["machine_id"], settings["threshold"]
        if probability < threshold - 0.1:
            self.armed[mid] = True
        active = any(a["status"] != "resolved" for a in self.db.rows("alerts", mid, 10000))
        if (
            probability <= threshold
            or not self.armed.get(mid, True)
            or active
            or now - self.last_trigger.get(mid, -1e12) < settings["cooldown"]
        ):
            return None
        alert = {
            "id": str(uuid4()),
            "machine_id": mid,
            "machine_name": machine["name"],
            "probability": probability,
            "failure_probability": probability,
            "threshold": threshold,
            "prediction_window_hours": 24,
            "severity": "critical",
            "status": "active",
            "timestamp": utcnow(),
            "message": "Equipment has exceeded the failure risk threshold.",
            "recommended_action": "Schedule a maintenance inspection.",
            "model_version": version,
            "delivery_status": "pending",
            "attempts": 0,
        }
        alert["alert_id"] = alert["id"]
        self.db.write("alerts", [alert])
        self.armed[mid], self.last_trigger[mid] = False, now
        return alert

    async def deliver(self, client: httpx.AsyncClient, alert: dict) -> None:
        if not self.db.exists("alerts", alert["id"]):
            self.db.write("alerts", [alert])
        for attempt in range(alert.get("attempts", 0), 3):
            if attempt:
                await asyncio.sleep(2 ** (attempt - 1))
            # Re-resolve external destinations on every attempt. Redirects are never followed.
            status, error, code = "failed", None, None
            try:
                validate_webhook(self.webhook)
                response = await client.post(self.webhook, json=alert, timeout=5, follow_redirects=False)
                code = response.status_code
                response.raise_for_status()
                status = "delivered"
            except (httpx.HTTPError, ValueError, OSError) as exc:
                error = str(exc)
            alert.update(delivery_status=status, attempts=attempt + 1)
            self.db.write(
                "alert_delivery_attempts",
                [
                    {
                        "id": str(uuid4()),
                        "machine_id": alert["machine_id"],
                        "timestamp": utcnow(),
                        "alert_id": alert["id"],
                        "attempt": attempt + 1,
                        "status": status,
                        "status_code": code,
                        "error": error,
                    }
                ],
            )
            # Atomic field updates preserve acknowledgments/resolutions even if
            # an API worker writes concurrently with this delivery worker.
            self.db.update_delivery(alert["id"], status, attempt + 1)
            if status == "delivered":
                return
