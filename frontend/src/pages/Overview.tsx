import {
  ArrowRight,
  AlertTriangle,
  Activity,
  ShieldCheck,
  Cpu,
} from "lucide-react";
import { Badge, Empty, Panel, Stat, Trend } from "../components/Primitives";
import { EquipmentTable } from "./Equipment";
import { percent, time, type Snapshot } from "../types";
export function Overview({
  data,
  history,
  onSelect,
  onAlerts,
}: {
  data: Snapshot;
  history: Record<string, unknown>[];
  onSelect: (id: string) => void;
  onAlerts: () => void;
}) {
  const ranked = [...data.machines].sort(
      (a, b) => (b.probability ?? -1) - (a.probability ?? -1),
    ),
    urgent = ranked[0],
    critical = data.machines.filter((m) => m.status === "critical"),
    active = data.alerts.filter((a) => a.status !== "resolved"),
    valid = data.machines.filter((m) => m.probability != null),
    average = valid.length
      ? valid.reduce((sum, m) => sum + (m.probability ?? 0), 0) / valid.length
      : null;
  return (
    <>
      <div className="stats">
        <Stat
          label="Total equipment"
          value={data.machines.length}
          hint="Simulated machines"
        />
        <Stat
          label="Healthy equipment"
          value={data.machines.filter((m) => m.status === "healthy").length}
          hint="Failure probability below 40%"
        />
        <Stat
          label="Warning equipment"
          value={data.machines.filter((m) => m.status === "warning").length}
          hint={`40% through ${percent(data.settings.threshold)}`}
        />
        <Stat
          label="Critical equipment"
          value={critical.length}
          hint={`Failure probability above ${percent(data.settings.threshold)}`}
        />
      </div>
      <div className="overview-main">
        <Panel
          title="Failure probability over time"
          subtitle="Average predicted risk of failure within 24 hours"
          action={
            <span className="live-label">
              <i />
              Live
            </span>
          }
        >
          <Trend
            data={history}
            threshold={data.settings.threshold}
            height={190}
          />
          <div className="chart-legend">
            <i />
            Average risk {percent(average)}{" "}
            <span className="threshold-legend">
              Alert threshold {percent(data.settings.threshold)}
            </span>
          </div>
        </Panel>
        <Panel
          title="Machines by risk"
          subtitle="Highest predicted risk first"
        >
          <div className="rank-list">
            {ranked.slice(0, 5).map((m, i) => (
              <button key={m.machine_id} onClick={() => onSelect(m.machine_id)}>
                <span>
                  <b>{i + 1}</b>
                  <span className="mono">
                    {m.machine_id}
                    <small>{m.name}</small>
                  </span>
                </span>
                <span>
                  <strong>{percent(m.probability)}</strong>
                  <small>
                    <Badge status={m.status} />
                  </small>
                </span>
              </button>
            ))}
          </div>
        </Panel>
      </div>
      {urgent && (
        <div
          className={`urgency-strip ${urgent.status === "critical" ? "critical" : urgent.status === "warning" ? "warning" : "neutral"}`}
        >
          <AlertTriangle size={18} />
          <strong>
            {critical.length ? "Check this machine" : "Highest risk"}
          </strong>
          <span>
            {urgent.name} ({urgent.machine_id}) has the highest estimated risk:{" "}
            {percent(urgent.probability)}.{" "}
            {critical.length > 0
              ? `${critical.length} equipment above the alert threshold.`
              : "Review live sensors and data freshness."}
          </span>
          <button onClick={() => onSelect(urgent.machine_id)}>
            Inspect equipment <ArrowRight size={14} />
          </button>
        </div>
      )}
      <Panel
        title="Equipment health"
          subtitle="Latest readings and model predictions for each machine"
      >
        <div className="fleet-summary">
          <span>
            <i />
            {Number(data.metrics.events_processed ?? 0).toLocaleString()} events
            processed
          </span>
          <span>
            {Number(data.metrics.throughput ?? 0).toFixed(1)} events / second
          </span>
          <span>{active.length} active alerts</span>
        </div>
        <EquipmentTable machines={data.machines} onSelect={onSelect} />
      </Panel>
      <div className="two-columns">
        <Panel
          title="Recent alerts"
          action={
            <button className="text-button" onClick={onAlerts}>
              View all <ArrowRight size={14} />
            </button>
          }
        >
          {data.alerts.length ? (
            <div className="recent-alerts">
              {data.alerts.slice(0, 4).map((a) => (
                <div key={a.id}>
                  <AlertTriangle size={18} />
                  <div>
                    <strong>{a.machine_name}</strong>
                    <p>{a.message}</p>
                  </div>
                  <small>{time(a.timestamp)}</small>
                </div>
              ))}
            </div>
          ) : (
            <Empty text="No alerts. Threshold crossings will appear here." />
          )}
        </Panel>
        <Panel title="System status" subtitle="Backend and model connection">
          <div className="health-list">
            <div>
              <ShieldCheck size={18} />
              <span>Database</span>
              <Badge
                status={String(data.metrics.database_status ?? "unknown")}
              />
            </div>
            <div>
              <Cpu size={18} />
              <span>Prediction model</span>
              <Badge
                status={
                  data.metrics.model_available ? "available" : "unavailable"
                }
              />
            </div>
            <div>
              <Activity size={18} />
              <span>Inference latency</span>
              <strong>
                {Number(data.metrics.inference_latency_ms ?? 0).toFixed(1)} ms
              </strong>
            </div>
            <div>
              <Activity size={18} />
              <span>Processing queue</span>
              <strong>{String(data.metrics.queue_depth ?? 0)} events</strong>
            </div>
          </div>
        </Panel>
      </div>
    </>
  );
}
