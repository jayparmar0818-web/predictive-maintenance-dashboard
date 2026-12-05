"""Rolling z-score monitoring against per-equipment training distributions."""

from collections import defaultdict, deque
from statistics import mean
from uuid import uuid4
from .database import utcnow


class DriftMonitor:
    def __init__(self):
        self.windows = defaultdict(lambda: defaultdict(lambda: deque(maxlen=2000)))
        self.last = {}
        self.count = defaultdict(int)

    def observe(self, event: dict, reference: dict, window: int, minimum: int) -> list[dict]:
        alerts = []
        for sensor, ref in reference.get(event["machine_id"], {}).items():
            value = event.get(sensor)
            if value is None or not isinstance(ref, dict):
                continue
            values = self.windows[event["machine_id"]][sensor]
            values.append(value)
            key = (event["machine_id"], sensor)
            self.count[key] += 1
            recent = list(values)[-window:]
            if len(recent) < minimum:
                continue
            score = abs(mean(recent) - ref["mean"]) / max(ref["std"], 1e-6)
            if score > 2.5 and (key not in self.last or (self.count[key] - self.last[key]) >= minimum):
                alerts.append(
                    {
                        "id": str(uuid4()),
                        "machine_id": event["machine_id"],
                        "sensor": sensor,
                        "score": round(score, 3),
                        "severity": "critical" if score > 4 else "warning",
                        "timestamp": utcnow(),
                        "message": "Recent distribution differs from training reference; this is not proof of equipment failure.",
                    }
                )
                self.last[key] = self.count[key]
        return alerts
