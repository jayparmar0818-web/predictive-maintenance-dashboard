"""Train and evaluate a temporally purged synthetic Random Forest classifier."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import hashlib
import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from simulator.generator import SensorSimulator
from datetime import timedelta
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    RocCurveDisplay,
    PrecisionRecallDisplay,
    ConfusionMatrixDisplay,
)
from shared.features import FeatureEngine
from shared.profiles import SENSORS
from ml.generate_dataset import generate_dataset


def evaluate(y, probability) -> dict:
    predicted = probability > 0.7
    cm = confusion_matrix(y, predicted, labels=[0, 1])
    return dict(
        accuracy=accuracy_score(y, predicted),
        precision=precision_score(y, predicted, zero_division=0),
        recall=recall_score(y, predicted, zero_division=0),
        f1=f1_score(y, predicted, zero_division=0),
        roc_auc=roc_auc_score(y, probability),
        pr_auc=average_precision_score(y, probability),
        brier_score=brier_score_loss(y, probability),
        confusion_matrix=cm.tolist(),
        false_positive_count=int(cm[0, 1]),
        false_negative_count=int(cm[1, 0]),
    )


def train(dataset: str = "data/historical.csv", artifacts: str = "ml/artifacts") -> dict:
    path = Path(artifacts)
    path.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(dataset) if Path(dataset).exists() else generate_dataset(output=dataset)
    frame = frame.sort_values(["timestamp", "machine_id"]).reset_index(drop=True)
    timestamps = pd.to_datetime(frame.timestamp, format="ISO8601")
    start, end = timestamps.min(), timestamps.max()
    first, second = start + (end - start) * 0.6, start + (end - start) * 0.8
    purge = pd.Timedelta(hours=24)
    train_mask = timestamps < first - purge
    validation_mask = (timestamps >= first) & (timestamps < second - purge)
    test_mask = timestamps >= second
    # Current/past-only extraction. Split boundary history is past observation, not labels.
    engine = FeatureEngine()
    features = pd.DataFrame([engine.push(event) for event in frame.to_dict("records")])
    target = frame.failure_within_24h
    xtrain, ytrain = features[train_mask], target[train_mask]
    xval, yval = features[validation_mask], target[validation_mask]
    xtest, ytest = features[test_mask], target[test_mask]
    # Deployment-cadence acceptance gate: historical cadence alone can favor
    # rolling-history features which mask a rapidly developing live fault.
    probe_engine = FeatureEngine()
    probe_simulator = SensorSimulator(seed=42)
    probe_start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    probe_rows = []
    for index in range(1045):
        raw = probe_simulator.generate("MCH-001", "normal" if index < 1000 else "overheating")
        raw["timestamp"] = (probe_start + timedelta(seconds=index)).isoformat()
        probe_rows.append(probe_engine.push(raw))
    probe = pd.DataFrame(probe_rows, columns=features.columns)
    feature_groups = {
        "all_causal_features": list(features.columns),
        "current_and_missing": SENSORS + [sensor + "_missing" for sensor in SENSORS],
    }
    candidates = []
    for group, selected in feature_groups.items():
        for leaf in [3, 12]:
            pipeline = Pipeline(
                [
                    ("columns", ColumnTransformer([("selected", "passthrough", selected)], remainder="drop")),
                    ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                    (
                        "forest",
                        RandomForestClassifier(
                            n_estimators=100,
                            min_samples_leaf=leaf,
                            max_depth=16,
                            class_weight="balanced_subsample",
                            random_state=42,
                            n_jobs=2,
                        ),
                    ),
                ]
            )
            pipeline.fit(xtrain, ytrain)
            prob = pipeline.predict_proba(xval)[:, 1]
            probe_peak = float(pipeline.predict_proba(probe.iloc[1000:])[:, 1].max())
            candidates.append(
                dict(
                    brier_score=brier_score_loss(yval, prob),
                    min_samples_leaf=leaf,
                    group=group,
                    selected=selected,
                    pipeline=pipeline,
                    cadence_probe_peak=probe_peak,
                    cadence_accepted=probe_peak > 0.7,
                )
            )
    eligible = [candidate for candidate in candidates if candidate["cadence_accepted"]]
    if not eligible:
        raise RuntimeError("No model meets live-cadence acceptance; refusing to publish artifacts")
    winner = min(eligible, key=lambda item: item["brier_score"])
    leaf, model = winner["min_samples_leaf"], winner["pipeline"]
    # Fit sigmoid on first half of validation, assess calibration on its second half.
    split = len(xval) // 2
    pv = np.clip(model.predict_proba(xval)[:, 1], 1e-6, 1 - 1e-6)
    logits = np.log(pv / (1 - pv)).reshape(-1, 1)
    calibration_times = timestamps[validation_mask].reset_index(drop=True)
    calibration_fit = calibration_times < calibration_times.iloc[split] - purge
    calibrator = LogisticRegression(random_state=42).fit(
        logits[calibration_fit], yval.iloc[np.flatnonzero(calibration_fit)]
    )
    raw_brier = brier_score_loss(yval.iloc[split:], pv[split:])
    calibrated_brier = brier_score_loss(yval.iloc[split:], calibrator.predict_proba(logits[split:])[:, 1])
    use_calibration = calibrated_brier < raw_brier
    if not use_calibration:
        calibrator = None
    probability = model.predict_proba(xtest)[:, 1]
    if calibrator is not None:
        clipped = np.clip(probability, 1e-6, 1 - 1e-6)
        probability = calibrator.predict_proba(np.log(clipped / (1 - clipped)).reshape(-1, 1))[:, 1]
    baseline = DummyClassifier(strategy="prior").fit(xtrain, ytrain)
    metrics = evaluate(ytest, probability)
    metrics.update(
        training_dataset_size=len(xtrain),
        validation_dataset_size=len(xval),
        testing_dataset_size=len(xtest),
        dataset_size=len(frame),
        threshold=0.7,
        class_distribution={str(k): int(v) for k, v in target.value_counts().items()},
        test_class_distribution={str(k): int(v) for k, v in ytest.value_counts().items()},
        baseline=evaluate(ytest, baseline.predict_proba(xtest)[:, 1]),
        validation_candidates=[
            {k: v for k, v in candidate.items() if k not in ["pipeline", "selected"]} for candidate in candidates
        ],
        selected_feature_group=winner["group"],
        calibration=dict(selected=use_calibration, raw_brier=raw_brier, calibrated_brier=calibrated_brier),
    )
    trained = datetime.now(timezone.utc).isoformat()
    version = "rf-24h-" + hashlib.sha256((trained + str(len(frame))).encode()).hexdigest()[:10]
    reference = {}
    train_rows = frame[train_mask]
    # Reference normal operating distributions, not the entire mixture of failure regimes.
    for mid, rows in train_rows[train_rows.operational_state == "normal"].groupby("machine_id"):
        reference[mid] = {
            sensor: dict(mean=float(rows[sensor].mean()), std=max(float(rows[sensor].std()), 0.001))
            for sensor in SENSORS
        }
    metadata = dict(
        model_version=version,
        trained_at=trained,
        prediction_window_hours=24,
        synthetic_data=True,
        algorithm="RandomForestClassifier",
        seed=42,
        window_seconds=3600,
        warmup_samples=3,
        feature_names=list(features.columns),
        selected_feature_names=winner["selected"],
        selected_feature_group=winner["group"],
        selected_min_samples_leaf=leaf,
        calibration="sigmoid" if use_calibration else "none",
        dataset_size=len(frame),
        train_size=len(xtrain),
        validation_size=len(xval),
        test_size=len(xtest),
        temporal_boundaries=dict(
            train_end=(first - purge).isoformat(),
            validation_start=first.isoformat(),
            validation_end=(second - purge).isoformat(),
            test_start=second.isoformat(),
            purge_hours=24,
        ),
        reference_distributions=reference,
        limitations="Synthetic academic demonstration. Probabilities are not industrial safety guarantees. Different sampling cadence may change rolling statistics.",
    )
    importance = sorted(
        [
            dict(feature=feature, importance=float(value))
            for feature, value in zip(winner["selected"], model.named_steps["forest"].feature_importances_)
        ],
        key=lambda row: row["importance"],
        reverse=True,
    )
    joblib.dump(dict(pipeline=model, calibrator=calibrator, metadata=metadata), path / "model.joblib")
    for filename, data in [
        ("model_metadata.json", metadata),
        ("evaluation_metrics.json", metrics),
        ("feature_importance.json", importance),
    ]:
        (path / filename).write_text(json.dumps(data, indent=2), encoding="utf-8")
    for filename, display in [
        ("confusion_matrix.png", lambda: ConfusionMatrixDisplay.from_predictions(ytest, probability > 0.7)),
        ("roc_curve.png", lambda: RocCurveDisplay.from_predictions(ytest, probability)),
        ("precision_recall_curve.png", lambda: PrecisionRecallDisplay.from_predictions(ytest, probability)),
    ]:
        display()
        plt.tight_layout()
        plt.savefig(path / filename, dpi=150)
        plt.close()
    # Curve points for genuine interactive frontend charts.
    from sklearn.metrics import roc_curve, precision_recall_curve

    fpr, tpr, _ = roc_curve(ytest, probability)
    precision, recall, _ = precision_recall_curve(ytest, probability)

    def thin(a):
        return np.linspace(0, len(a) - 1, min(150, len(a)), dtype=int)

    metrics["roc_curve"] = [dict(fpr=float(fpr[i]), tpr=float(tpr[i])) for i in thin(fpr)]
    metrics["precision_recall_curve"] = [
        dict(recall=float(recall[i]), precision=float(precision[i])) for i in thin(recall)
    ]
    (path / "evaluation_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k not in ["roc_curve", "precision_recall_curve"]}, indent=2))
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="data/historical.csv")
    parser.add_argument("--artifacts", default="ml/artifacts")
    args = parser.parse_args()
    train(args.dataset, args.artifacts)
