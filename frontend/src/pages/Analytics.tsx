import { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { Badge, Empty, Panel, Stat, Trend } from "../components/Primitives";
import { api } from "../services/api";
import { EquipmentTable } from "./Equipment";
import { percent, time, type Snapshot } from "../types";
type Json = Record<string, unknown>;
function useModel() {
  const [metrics, setMetrics] = useState<Json>({}),
    [metadata, setMetadata] = useState<Json>({}),
    [importance, setImportance] = useState<
      { feature: string; importance: number }[]
    >([]),
    [error, setError] = useState("");
  useEffect(() => {
    let stop = false;
    void Promise.all([
      api<Json>("/model/metrics"),
      api<Json>("/model/metadata"),
      api<unknown>("/model/feature-importance"),
    ])
      .then(([m, md, fi]) => {
        if (stop) return;
        setMetrics(m);
        setMetadata(md);
        const rows = Array.isArray(fi)
          ? fi
          : typeof fi === "object" && fi !== null
            ? Object.entries(fi).map(([feature, importance]) => ({
                feature,
                importance,
              }))
            : [];
        setImportance(
          rows
            .map((r) => ({
              feature: String(r.feature ?? r.name ?? ""),
              importance: Number(r.importance ?? r.value ?? 0),
            }))
            .sort((a, b) => b.importance - a.importance),
        );
      })
      .catch((e) => setError(String(e)));
    return () => {
      stop = true;
    };
  }, []);
  return { metrics, metadata, importance, error };
}
function Importance({
  rows,
}: {
  rows: { feature: string; importance: number }[];
}) {
  if (!rows.length)
    return (
      <Empty text="Feature importance unavailable until a model is trained." />
    );
  return (
    <div className="importance">
      {rows.slice(0, 12).map((r) => (
        <div key={r.feature}>
          <div className="spread">
            <span>{r.feature.replaceAll("_", " ")}</span>
            <strong>{percent(r.importance)}</strong>
          </div>
          <div className="risk-track">
            <i
              style={{
                width: `${(r.importance / Math.max(...rows.map((x) => x.importance))) * 100}%`,
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
export function Analytics({
  data,
  history,
  onSelect,
}: {
  data: Snapshot;
  history: Json[];
  onSelect: (id: string) => void;
}) {
  const model = useModel(),
    [machine, setMachine] = useState(data.machines[0]?.machine_id ?? ""),
    [predictions, setPredictions] = useState<Json[]>([]);
  useEffect(() => {
    if (!machine) return;
    let done = false;
    void api<Json[]>(`/machines/${machine}/predictions?limit=100`)
      .then((r) => {
        if (!done) setPredictions(r);
      })
      .catch(() => {});
    return () => {
      done = true;
    };
  }, [machine, data.metrics.events_processed]);
  const ranked = [...data.machines].sort(
    (a, b) => (b.probability ?? -1) - (a.probability ?? -1),
  );
  return (
    <>
      <div className="notice">
        Probabilities estimate failure in the next 24 hours using synthetic
        training data. They are not guaranteed outcomes or a certified
        industrial safety assessment.
      </div>
      <div className="stats">
        <Stat
          label="Alert threshold"
          value={percent(data.settings.threshold)}
        />
        <Stat
          label="Model version"
          value={String(
            model.metadata.version ??
              model.metadata.model_version ??
              "Unavailable",
          )}
        />
        <Stat
          label="Model type"
          value="Random Forest"
          hint="Binary classifier"
        />
        <Stat label="Prediction window" value="24 hours" />
      </div>
      <div className="two-columns">
        <Panel
          title="Failure probability by equipment"
          subtitle="Current genuine model inference"
        >
          <div style={{ height: 300 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={ranked}
                layout="vertical"
                margin={{ left: 5, right: 20 }}
              >
                <CartesianGrid stroke="#e0e4e9" horizontal={false} />
                <XAxis
                  type="number"
                  domain={[0, 1]}
                  tickFormatter={(v) => percent(v)}
                  tick={{ fill: "#647080", fontSize: 11 }}
                />
                <YAxis
                  type="category"
                  dataKey="machine_id"
                  tick={{ fill: "#647080", fontSize: 11 }}
                  width={80}
                />
                <Tooltip
                  contentStyle={{
                    background: "#ffffff",
                    border: "1px solid #e0e4e9",
                  }}
                />
                <Bar
                  dataKey="probability"
                  fill="#3b82f6"
                  radius={[0, 3, 3, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel
          title="Global feature importance"
          subtitle="Training-wide importance; not an explanation of an individual prediction."
        >
          <Importance rows={model.importance} />
        </Panel>
      </div>
      <Panel title="Live fleet risk trend">
        <Trend data={history} threshold={data.settings.threshold} />
      </Panel>
      <Panel title="Equipment risk ranking">
        <EquipmentTable machines={ranked} onSelect={onSelect} />
      </Panel>
      <Panel
        title="Prediction history"
        action={
          <select
            aria-label="Prediction equipment"
            value={machine}
            onChange={(e) => setMachine(e.target.value)}
          >
            {data.machines.map((m) => (
              <option key={m.machine_id} value={m.machine_id}>
                {m.name}
              </option>
            ))}
          </select>
        }
      >
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Failure probability</th>
                <th>Model version</th>
              </tr>
            </thead>
            <tbody>
              {predictions.slice(0, 25).map((p, i) => (
                <tr key={i}>
                  <td>{time(String(p.timestamp))}</td>
                  <td>
                    {percent(Number(p.probability ?? p.failure_probability))}
                  </td>
                  <td className="mono">
                    {String(p.model_version ?? model.metadata.version ?? "—")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!predictions.length && <Empty />}
      </Panel>
    </>
  );
}
const definitions: Record<string, string> = {
  accuracy: "Fraction of all test predictions classified correctly.",
  precision: "Fraction of predicted failures that truly fail in 24h.",
  recall: "Fraction of actual upcoming failures detected.",
  f1: "Harmonic mean of precision and recall.",
  roc_auc: "Ranking performance across classification thresholds.",
  pr_auc: "Precision–recall area; useful for imbalanced outcomes.",
  brier_score: "Mean squared probability error; lower is better.",
};
export function Performance() {
  const { metrics, metadata, importance, error } = useModel();
  const measured = (metrics.test ??
    metrics.random_forest ??
    metrics.model ??
    metrics) as Json;
  const baseline = (metrics.baseline ?? metrics.dummy_classifier ?? {}) as Json;
  return (
    <>
      <div className="notice">
        Evaluation on an untouched temporal test partition of synthetic
        historical data. Metrics describe this academic simulation.
      </div>
      {error && <div className="error">{error}</div>}
      <div className="model-metrics">
        {Object.entries(definitions).map(([k, description]) => (
          <Stat
            key={k}
            label={k.replaceAll("_", " ").toUpperCase()}
            value={
              typeof measured[k] === "number"
                ? Number(measured[k]).toFixed(4)
                : "Unavailable"
            }
            hint={description}
          />
        ))}
      </div>
      <div className="two-columns">
        <Panel title="Model registry">
          <dl className="key-values">
            {Object.entries(metadata)
              .filter(([k]) =>
                [
                  "model_version",
                  "trained_at",
                  "prediction_window_hours",
                  "synthetic_data",
                  "algorithm",
                  "seed",
                  "window_seconds",
                  "warmup_samples",
                  "calibration",
                  "training_period",
                  "validation_period",
                  "test_period",
                ].includes(k),
              )
              .map(([k, v]) => (
                <div key={k}>
                  <dt>{k.replaceAll("_", " ")}</dt>
                  <dd>
                    {typeof v === "object" ? JSON.stringify(v) : String(v)}
                  </dd>
                </div>
              ))}
          </dl>
        </Panel>
        <Panel
          title="Global feature importance"
          subtitle="Overall contribution to forest splits; not individual causal explanations."
        >
          <Importance rows={importance} />
        </Panel>
      </div>
      <div className="stats">
        <Stat
          label="Historical records"
          value={Number(metrics.dataset_size ?? 0).toLocaleString()}
        />
        <Stat
          label="Training records"
          value={Number(metrics.training_dataset_size ?? 0).toLocaleString()}
        />
        <Stat
          label="Validation records"
          value={Number(metrics.validation_dataset_size ?? 0).toLocaleString()}
        />
        <Stat
          label="Test records"
          value={Number(metrics.testing_dataset_size ?? 0).toLocaleString()}
        />
      </div>
      <Panel title="Test error counts & class distribution">
        <dl className="key-values">
          {[
            "false_positive_count",
            "false_negative_count",
            "class_distribution",
          ].map((k) => (
            <div key={k}>
              <dt>{k.replaceAll("_", " ")}</dt>
              <dd>
                {typeof metrics[k] === "object"
                  ? Object.entries(metrics[k] as Record<string, unknown>)
                      .map(
                        ([label, count]) =>
                          `${label === "1" ? "Failure within 24h" : "No failure within 24h"}: ${Number(count).toLocaleString()}`,
                      )
                      .join(" · ")
                  : String(metrics[k] ?? "Unavailable")}
              </dd>
            </div>
          ))}
        </dl>
      </Panel>
      <div className="two-columns">
        {[
          ["confusion_matrix", "Confusion matrix"],
          ["roc_curve", "ROC curve"],
          ["precision_recall_curve", "Precision–recall curve"],
        ].map(([file, label]) => (
          <Panel title={label} key={file}>
            <img
              className="evaluation-chart"
              alt={`${label} from actual model evaluation`}
              src={`/api/model/charts/${file}.png`}
              onError={(e) => {
                e.currentTarget.style.display = "none";
                e.currentTarget.parentElement?.setAttribute(
                  "data-chart-unavailable",
                  "Evaluation chart unavailable",
                );
              }}
            />
          </Panel>
        ))}
        <Panel
          title="Dummy classifier baseline"
          subtitle="Untuned reference evaluated on the same test period."
        >
          <dl className="key-values">
            {Object.entries(baseline).map(([k, v]) => (
              <div key={k}>
                <dt>{k.replaceAll("_", " ")}</dt>
                <dd>{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
              </div>
            ))}
          </dl>
          {!Object.keys(baseline).length && (
            <Empty text="Baseline metrics unavailable." />
          )}
        </Panel>
      </div>
      <Panel
        title="Evaluation record"
        subtitle="Full measured artifact, including class distributions, dataset sizes and error counts."
      >
        <pre className="json-record">{JSON.stringify(metrics, null, 2)}</pre>
      </Panel>
      <Badge status={error ? "unavailable" : "synthetic data"} />
    </>
  );
}
