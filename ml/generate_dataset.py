"""Reproducible 100k records, labels derived from recorded future failure times."""

import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from shared.profiles import MACHINES, SENSORS
from simulator.generator import sensor_values


def labels_from_failures(times, failures, observed_until: float) -> np.ndarray:
    times = np.asarray(times, dtype=float)
    failures = np.asarray(sorted(failures), dtype=float)
    index = np.searchsorted(failures, times, side="right")
    next_failure = (
        np.where(index < len(failures), failures[np.minimum(index, len(failures) - 1)], np.inf)
        if len(failures)
        else np.full(len(times), np.inf)
    )
    labels = ((next_failure - times) <= 24).astype(float)
    labels[times + 24 > observed_until] = np.nan
    return labels


def generate_dataset(rows: int = 100000, seed: int = 42, output: str = "data/historical.csv") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    per_machine = rows // len(MACHINES)
    # Observe another 24h beyond the requested labeled records to avoid censoring.
    total_hours = per_machine / 12 + 24
    records, failure_records = [], []
    start = pd.Timestamp("2025-01-01T00:00:00Z")
    for machine in MACHINES:
        mid = machine["machine_id"]
        failures = []
        when = float(rng.uniform(90, 140))
        while when < total_hours:
            failures.append(when)
            failure_records.append(
                dict(machine_id=mid, failure_timestamp=(start + pd.Timedelta(hours=when)).isoformat())
            )
            when += float(rng.uniform(100, 180))
        times = np.arange(per_machine) / 12
        labels = labels_from_failures(times, failures, total_hours)
        modes = rng.choice(
            ["multiple", "overheating", "vibration", "pressure", "overload", "electrical", "lubrication"], len(failures)
        )
        onset_hours = rng.choice([1.0, 12.0, 48.0], len(failures), p=[0.15, 0.2, 0.65])
        for idx, hour in enumerate(times):
            fi = np.searchsorted(failures, hour, side="right")
            remaining = failures[fi] - hour if fi < len(failures) else 100
            degradation = max(0, 1 - remaining / (onset_hours[fi] if fi < len(failures) else 48))
            mode = modes[fi] if fi < len(failures) else "multiple"
            values = sensor_values(rng, mid, degradation, mode)
            # Healthy operation includes load transients; imperfections remain realistic.
            if rng.random() < 0.008:
                values["temperature"] += float(rng.uniform(8, 24))
            if rng.random() < 0.025:
                values[rng.choice(SENSORS)] = np.nan
            records.append(
                dict(
                    event_id=f"{mid}-{idx}",
                    machine_id=mid,
                    equipment_type=machine["equipment_type"],
                    timestamp=(start + pd.Timedelta(minutes=idx * 5)).isoformat(),
                    operational_state="degrading" if degradation > 0 else "normal",
                    failure_within_24h=int(labels[idx]),
                    **values,
                )
            )
    frame = pd.DataFrame(records).sort_values(["timestamp", "machine_id"]).reset_index(drop=True)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, index=False)
    pd.DataFrame(failure_records).to_csv(Path(output).with_name("failure_events.csv"), index=False)
    return frame


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=100000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="data/historical.csv")
    args = parser.parse_args()
    frame = generate_dataset(args.rows, args.seed, args.output)
    print(f"Generated {len(frame)} labeled records, positive rate {frame.failure_within_24h.mean():.3f}")
