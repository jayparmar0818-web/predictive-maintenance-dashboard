# Machine learning methodology and measured results

This is an academic model trained on synthetic data. It is not a certified industrial safety system, and an estimated failure probability is not a guaranteed real-world outcome. No external dataset or paid service is used. Training and serving use the same `shared/features.py` implementation.

## Historical data and target

`python -m ml.generate_dataset` creates 100,000 observations (10,000 per machine) with deterministic NumPy seed 42. Seven sensors follow equipment-specific operating baselines, correlated load noise, degradation, occasional transient spikes, and missing readings. There are ten distinct equipment types.

An independent simulated renewal process schedules actual failure events at intervals of 100–180 hours. These events are written to `data/failure_events.csv`. Degradation begins 1, 12, or 48 hours before a scheduled failure to represent fast and slow faults. Sensor values do not define the target. For each observation at time t, the label is one exactly when a recorded failure falls in (t, t + 24h]. Generation observes an extra 24 hours after the final requested record. The generic labeling function censors records lacking full future observation rather than assigning a false negative. Failure timestamps, operational state, timestamps, IDs, and labels are excluded from model features.

## Preprocessing and causal features

Raw values outside configured physical ranges, non-finite values, and nulls are treated as missing. A valid prior reading can fill a gap of at most 30 seconds. Longer gaps retain NaN and use medians fitted exclusively on the training partition. Every sensor includes a missing indicator; missing values never default to zero. Unknown machines, timestamps without time zones, invalid timestamps, and non-increasing timestamps are rejected. Backend validation additionally tracks duplicate event IDs and data quality counters.

Sensor values are normalized by engineering baselines fixed before training. Per-machine, trailing one-hour windows provide current values, mean, standard deviation, minimum, maximum, temperature and vibration change rates, lubrication depletion rate, pressure fluctuations, and electrical load. Equipment type is one-hot encoded. Histories are isolated per machine, bounded to 4,096 samples, and use past/current observations only. The first two live observations have no reported probability; inference becomes available after three accepted observations.

## Temporal evaluation and model selection

Global chronological split boundaries are 60% / 80% of elapsed observation time. Training labels are purged for 24 hours before validation begins; validation labels are purged for 24 hours before the untouched test set begins. Causal sensor context may precede a split boundary, but future observations and held-out labels never enter fitting. Final sizes are 57,120 training, 17,120 validation, and 20,000 test records. The excluded 5,760 rows comprise the two boundary purges.

Four seeded Random Forest candidates use 100 trees, maximum depth 16, balanced subsample class weights, and minimum leaf sizes 3 and 12. Two feature groups are evaluated: all causal features, and current sensor values plus missing indicators. An independent deployment acceptance probe simulates 1,000 normal one-second observations followed by a 45-reading overheating ramp. Candidates must produce a probability above 0.70 during that genuine fault scenario; no probabilities are assigned by the probe. Among eligible candidates, selection minimizes validation Brier score. The selected model uses current values and missing indicators with leaf size 3. Equipment-specific baseline normalization still captures engineering differences across types; rolling and type features are calculated by the shared feature engine but excluded from the deployed forest after this evaluation. A sigmoid calibrator fits forest log-odds on the first validation half, with a further 24-hour purge before the second half. Calibration is selected only when it improves Brier score on that second half. Calibration was rejected in the delivered artifact: it increased held-validation Brier score from 0.076813 to 0.078303. The forest probabilities are served directly. The final test data is evaluated once after model and calibration selection. A prior-probability DummyClassifier provides a baseline.

## Measured held-out results

The operational threshold is strictly greater than 0.70.

| Metric | Random Forest | Dummy baseline |
|---|---:|---:|
| Accuracy | 0.964550 | 0.835150 |
| Precision | 0.957567 | 0.000000 |
| Recall | 0.821353 | 0.000000 |
| F1 | 0.884245 | 0.000000 |
| ROC-AUC | 0.934306 | 0.500000 |
| PR-AUC | 0.904866 | 0.164850 |
| Brier score | 0.039507 | 0.137732 |

Test confusion matrix: TN 16,583; FP 120; FN 589; TP 2,708. Dataset class counts: 83,743 negative and 16,257 positive. Test class counts: 16,703 negative and 3,297 positive. Accuracy measures total correct predictions; precision measures the correctness of positive predictions; recall measures detected positive outcomes; F1 balances precision and recall. ROC-AUC and PR-AUC summarize ranking across thresholds; lower Brier score indicates better probability error. The baseline predicts the training positive rate and produces no positive classification at a 0.70 threshold.

All numbers above come from `ml/artifacts/evaluation_metrics.json`; the dashboard reads those artifacts rather than hardcoding results. The artifacts include true ROC/PR curve samples, confusion matrix PNG, ROC PNG, PR PNG, sorted global feature importance, model metadata, and serialized pipeline/calibrator. Global feature importance describes the forest overall; it is not a causal or individual prediction explanation.

## Serving and operational limitations

`python -m uvicorn ml.model_server:app --host 127.0.0.1 --port 8001` loads the trusted local Joblib artifact at startup. `/readiness` reports failure if unavailable. `/predict` validates a bounded event batch, extracts causal features under a lock, runs real batch `predict_proba`, applies the selected calibrator, and reports model version and measured latency. It returns no random fallback. Invalid events are identified individually; model failures return service-unavailable responses.

Historical observations are sampled every five minutes; live observations default to one second. Although window duration and feature code are identical, sampling density and accelerated demonstration degradation change rolling distributions. The initial all-feature forests favored rolling means/minima and failed the deployment acceptance probe (peak risks 0.411 and 0.444). Those candidates were rejected despite better validation Brier scores of 0.04796 and 0.04818. Current-value candidates passed the same probe (peak risks 0.99724 and 0.99596), with validation Brier scores of 0.05755 and 0.05961; leaf size 3 was selected. This is an explicit tradeoff: slightly worse historical evaluation in return for correct operation at the supported live cadence, without overriding probabilities. All candidate results are preserved in evaluation_metrics.json.

The regression suite now verifies that a long normal live history does not mask gradual overheating, and separately checks a failure scenario through genuine trained-model inference. Neither simulator nor backend assigns failure probabilities. Different scenario durations, seeds, prior history, and loads can still change results. Current-only feature selection sacrifices temporal context; the rolling feature computation remains available for future models trained on representative cadence-matched data. For robust production use, collect representative real telemetry at matching cadence, include labeled rapid failures, validate across sites/equipment, and reassess calibration and thresholds.

Drift references use normal-operation training observations for each equipment/sensor, preserving type-specific baselines. Distribution changes are warnings, not proof of hardware failure. Joblib files must remain trusted local artifacts; never load arbitrary uploads. The current model has no online retraining and is reloaded on service restart after `python -m ml.train_model`.
