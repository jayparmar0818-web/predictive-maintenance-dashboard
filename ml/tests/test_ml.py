from datetime import datetime, timedelta, timezone
import math
import numpy as np
import pytest
from fastapi.testclient import TestClient
from shared.features import FeatureEngine
from shared.profiles import MACHINES, SENSORS
from simulator.generator import SensorSimulator
from ml.generate_dataset import labels_from_failures
from ml.inference import Predictor


def event(seconds=0, mid="MCH-001", **values):
    return dict(
        machine_id=mid,
        timestamp=(datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)).isoformat(),
        **{**MACHINES[int(mid[-3:]) - 1]["baseline"], **values},
    )


def test_inventory_and_generator():
    simulator = SensorSimulator(42)
    assert len(MACHINES) == 10
    for machine in MACHINES:
        result = simulator.generate(machine["machine_id"])
        assert all(sensor in result for sensor in SENSORS)
        assert result["timestamp"].endswith("+00:00")


def test_future_event_labels_and_censoring():
    labels = labels_from_failures([0, 1, 24, 25, 48, 49, 80], [25, 73], 100)
    assert labels[:6].tolist() == [0, 1, 1, 0, 0, 1]
    assert math.isnan(labels[-1])


def test_exact_failure_is_not_future_failure():
    assert labels_from_failures([24, 25], [25], 100).tolist() == [1, 0]


def test_empty_failure_list():
    assert labels_from_failures([0, 1], [], 100).tolist() == [0, 0]


def test_causal_rolling_statistics_and_machine_isolation():
    engine = FeatureEngine()
    first = engine.push(event(0, temperature=60))
    engine.push(event(1, mid="MCH-002", temperature=200))
    second = engine.push(event(10, temperature=120))
    assert first["temperature_mean"] == 1
    assert second["temperature_mean"] == 1.5
    assert second["temperature_max"] == 2
    assert engine.warmup("MCH-001")
    engine.push(event(20))
    assert not engine.warmup("MCH-001")


def test_time_window_evicts_history():
    engine = FeatureEngine(window_seconds=60)
    engine.push(event(0, temperature=120))
    result = engine.push(event(61, temperature=60))
    assert result["temperature_mean"] == 1


def test_missing_uses_short_last_valid_then_training_imputer():
    engine = FeatureEngine()
    engine.push(event(0, temperature=66))
    short = engine.push(event(5, temperature=None))
    assert short["temperature_missing"] == 1
    assert short["temperature"] == 1.1
    long = engine.push(event(40, temperature=None))
    assert math.isnan(long["temperature"])


@pytest.mark.parametrize("value", [float("inf"), float("nan"), -100, True])
def test_invalid_readings_are_missing(value):
    engine = FeatureEngine()
    result = engine.push(event(temperature=value))
    assert result["temperature_missing"] == 1
    assert math.isnan(result["temperature"])


def test_unknown_machine_and_invalid_timestamp():
    engine = FeatureEngine()
    with pytest.raises(ValueError):
        engine.push(event(mid="MCH-001") | {"machine_id": "unknown"})
    with pytest.raises(ValueError):
        engine.push(event() | {"timestamp": "yesterday"})
    with pytest.raises(ValueError):
        engine.push(event() | {"timestamp": "2025-01-01T00:00:00"})


def test_out_of_order_rejected():
    engine = FeatureEngine()
    engine.push(event(5))
    with pytest.raises(ValueError):
        engine.push(event(4))
    with pytest.raises(ValueError):
        engine.push(event(5))


def test_scenarios_change_sensors_without_predictions():
    sim = SensorSimulator(12)
    normal = sim.generate("MCH-001")
    degraded = [sim.generate("MCH-001", "multiple") for _ in range(45)][-1]
    assert degraded["temperature"] > normal["temperature"] + 50
    assert degraded["vibration"] > normal["vibration"] + 8
    assert "probability" not in degraded
    missing = sim.generate("MCH-001", "missing")
    assert any(missing[s] is None for s in SENSORS)


def test_missing_model_has_no_random_fallback(tmp_path):
    predictor = Predictor(tmp_path)
    assert not predictor.ready
    with pytest.raises(RuntimeError):
        predictor.predict([event()])


def test_trained_model_warmup_and_actual_degradation():
    predictor = Predictor()
    if not predictor.ready:
        pytest.skip("Train model first")
    results = predictor.predict([event(i) for i in range(4)])
    assert results[0]["probability"] is None
    assert 0 <= results[-1]["probability"] <= 1
    sim = SensorSimulator(10)
    degraded = []
    for i in range(45):
        raw = sim.generate("MCH-001", "overheating")
        raw["timestamp"] = event(5 + i)["timestamp"]
        degraded.append(raw)
    risks = predictor.predict(degraded)
    assert max(result["probability"] or 0 for result in risks) > 0.7
    assert predictor.predict([event(0)])[0]["error"]


def test_model_http_schema_and_readiness():
    from ml.model_server import app

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/predict", json={"events": []}).status_code == 422
        if client.get("/readiness").status_code == 200:
            reply = client.post("/predict", json={"events": [event(0), event(1), event(2)]})
            assert reply.status_code == 200
            assert reply.json()["predictions"][-1]["probability"] is not None


def test_live_fault_after_long_normal_history():
    """A one-second live history must not mask a newly developing fault."""
    predictor = Predictor()
    if not predictor.ready:
        pytest.skip("Train model first")
    simulator = SensorSimulator(seed=42)
    events = []
    for index in range(1045):
        raw = simulator.generate("MCH-001", "normal" if index < 1000 else "overheating")
        raw["timestamp"] = event(index)["timestamp"]
        events.append(raw)
    results = predictor.predict(events)
    assert results[999]["probability"] < 0.4
    assert max(result["probability"] or 0 for result in results[1000:]) > 0.7


def test_failure_scenario_is_measured_by_model():
    predictor = Predictor()
    if not predictor.ready:
        pytest.skip("Train model first")
    simulator = SensorSimulator(seed=42)
    events = []
    for index in range(10):
        raw = simulator.generate("MCH-001", "failure")
        raw["timestamp"] = event(index)["timestamp"]
        events.append(raw)
    result = predictor.predict(events)[-1]
    assert result["probability"] > 0.7
    assert result["model_version"] == predictor.bundle["metadata"]["model_version"]
