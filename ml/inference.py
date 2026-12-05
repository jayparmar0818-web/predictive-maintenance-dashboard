"""Validated, stateful batch model inference; no fabricated fallback predictions."""

import os
from pathlib import Path
from time import perf_counter
import joblib
import numpy as np
import pandas as pd
from shared.features import FeatureEngine


class Predictor:
    def __init__(self, artifact_dir: str | Path | None = None) -> None:
        directory = Path(artifact_dir or os.getenv("ARTIFACT_DIR", "ml/artifacts"))
        self.engine = FeatureEngine()
        self.bundle = None
        self.load_error = None
        self.failures = 0
        self.requests = 0
        self.total_latency_ms = 0.0
        try:
            self.bundle = joblib.load(directory / "model.joblib")
        except Exception as exc:
            self.load_error = str(exc)

    @property
    def ready(self) -> bool:
        return self.bundle is not None

    def predict(self, events: list[dict]) -> list[dict]:
        started = perf_counter()
        if not self.ready:
            raise RuntimeError("Model unavailable: " + str(self.load_error))
        features, results, valid_indices = [], [], []
        for event in events:
            result = dict(
                machine_id=event.get("machine_id"),
                event_id=event.get("event_id"),
                probability=None,
                model_version=self.bundle["metadata"]["model_version"],
                warmup=True,
            )
            try:
                features.append(self.engine.push(event))
                valid_indices.append(len(results))
                result["warmup"] = self.engine.warmup(event["machine_id"])
            except (KeyError, ValueError, TypeError) as exc:
                self.failures += 1
                result["error"] = str(exc)
            results.append(result)
        if features:
            matrix = pd.DataFrame(features, columns=self.bundle["metadata"]["feature_names"])
            probability = self.bundle["pipeline"].predict_proba(matrix)[:, 1]
            if self.bundle["calibrator"] is not None:
                p = np.clip(probability, 1e-6, 1 - 1e-6)
                probability = self.bundle["calibrator"].predict_proba(np.log(p / (1 - p)).reshape(-1, 1))[:, 1]
            for i, p in zip(valid_indices, probability):
                if not results[i]["warmup"]:
                    results[i]["probability"] = float(p)
        elapsed = (perf_counter() - started) * 1000
        self.requests += len(events)
        self.total_latency_ms += elapsed
        for result in results:
            result["inference_latency_ms"] = elapsed / max(1, len(events))
        return results
