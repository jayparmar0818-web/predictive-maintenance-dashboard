"""Synthetic sensors; failure scores are never generated here."""

from datetime import datetime, timezone
import uuid
import numpy as np
from shared.profiles import PROFILES, SENSORS, SCENARIOS


def sensor_values(
    rng: np.random.Generator, machine_id: str, degradation: float = 0.0, mode: str = "multiple"
) -> dict[str, float]:
    base = PROFILES[machine_id]["baseline"]
    load = rng.normal(0, 0.015)
    values = {s: float(v * (1 + load + rng.normal(0, 0.012))) for s, v in base.items()}
    effects = {
        "temperature": 65,
        "vibration": 10,
        "pressure": -35,
        "rpm": -420,
        "voltage": -25,
        "current": 22,
        "lubrication_level": -75,
    }
    groups = {
        "overheating": ["temperature", "current"],
        "vibration": ["vibration", "rpm"],
        "pressure": ["pressure"],
        "overload": ["current", "temperature", "rpm"],
        "electrical": ["voltage", "current"],
        "lubrication": ["lubrication_level", "vibration"],
    }
    for sensor in groups.get(mode, SENSORS):
        values[sensor] += effects[sensor] * degradation
    return {s: round(max(0, min(100, v)) if s == "lubrication_level" else max(0, v), 3) for s, v in values.items()}


class SensorSimulator:
    def __init__(self, seed: int = 42) -> None:
        self.rng = np.random.default_rng(seed)
        self.steps = {}
        self.previous_scenario = {}

    def generate(self, machine_id: str, scenario: str = "normal") -> dict:
        if machine_id not in PROFILES or scenario not in SCENARIOS:
            raise ValueError("Unknown machine or simulation scenario")
        if self.previous_scenario.get(machine_id) != scenario:
            self.steps[machine_id] = 0
        self.previous_scenario[machine_id] = scenario
        self.steps[machine_id] = self.steps.get(machine_id, 0) + 1
        step = self.steps[machine_id]
        # Accelerated demonstration degradation takes about 40 readings.
        severity = (
            min(1.3, step / 35)
            if scenario not in ["normal", "high_velocity", "recovery", "missing", "drift", "spikes"]
            else 0
        )
        if scenario == "failure":
            severity = 1.3
        values = sensor_values(self.rng, machine_id, severity, scenario)
        if scenario == "missing":
            values[self.rng.choice(SENSORS)] = None
        elif scenario == "drift":
            values["temperature"] += min(40, step * 0.8)
        elif scenario == "spikes" and step % 4 == 0:
            values["temperature"] += 70
        return dict(
            event_id=str(uuid.uuid4()),
            machine_id=machine_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            **values,
        )
