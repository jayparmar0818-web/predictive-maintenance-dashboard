"""Identical causal one-hour feature windows for training and streaming."""

from collections import defaultdict, deque
from datetime import datetime, timezone
import math
import numpy as np
from shared.profiles import SENSORS, PROFILES, RANGES, MACHINES


def parse_time(value: str) -> datetime:
    result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return result.astimezone(timezone.utc)


class FeatureEngine:
    def __init__(self, window_seconds: int = 3600, max_samples: int = 4096) -> None:
        self.window_seconds = window_seconds
        self.history = defaultdict(lambda: deque(maxlen=max_samples))
        self.last_valid = defaultdict(dict)

    def push(self, event: dict) -> dict[str, float]:
        mid = event["machine_id"]
        if mid not in PROFILES:
            raise ValueError("Unknown equipment ID")
        timestamp = parse_time(event["timestamp"]).timestamp()
        history = self.history[mid]
        if history and timestamp <= history[-1][0]:
            raise ValueError("Out-of-order or duplicate timestamp")
        baseline = PROFILES[mid]["baseline"]
        current, missing = [], []
        for sensor in SENSORS:
            raw = event.get(sensor)
            valid = (
                isinstance(raw, (int, float))
                and not isinstance(raw, bool)
                and math.isfinite(raw)
                and RANGES[sensor][0] <= raw <= RANGES[sensor][1]
            )
            missing.append(float(not valid))
            if valid:
                self.last_valid[mid][sensor] = (timestamp, float(raw))
            else:
                previous = self.last_valid[mid].get(sensor)
                raw = previous[1] if previous and timestamp - previous[0] <= 30 else float("nan")
            current.append(float(raw) / baseline[sensor])
        history.append((timestamp, current))
        while history and timestamp - history[0][0] > self.window_seconds:
            history.popleft()
        matrix = np.asarray([row[1] for row in history])
        features = {}
        for i, sensor in enumerate(SENSORS):
            column = matrix[:, i]
            finite = column[np.isfinite(column)]
            features[sensor] = current[i]
            features[sensor + "_missing"] = missing[i]
            for suffix, function in [("mean", np.mean), ("std", np.std), ("min", np.min), ("max", np.max)]:
                features[sensor + "_" + suffix] = float(function(finite)) if len(finite) else float("nan")
        elapsed = max(1, timestamp - history[0][0])
        for sensor in ["temperature", "vibration", "lubrication_level"]:
            i = SENSORS.index(sensor)
            features[sensor + "_rate_per_hour"] = (current[i] - matrix[0, i]) * 3600 / elapsed
        features["pressure_fluctuation"] = features["pressure_std"]
        features["electrical_load"] = current[4] * current[5]
        for machine in MACHINES:
            features["type_" + machine["machine_id"]] = float(mid == machine["machine_id"])
        return features

    def warmup(self, machine_id: str) -> bool:
        return len(self.history[machine_id]) < 3
