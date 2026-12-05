import { useEffect, useState } from "react";
import { Pause, Play, Download, Check, RotateCcw } from "lucide-react";
import { Badge, Empty, Panel, Stat, Trend } from "../components/Primitives";
import { api } from "../services/api";
import { sensors, percent, time, type Snapshot, type Alert } from "../types";
export function Alerts({
  data,
  refresh,
  notify,
}: {
  data: Snapshot;
  refresh: () => Promise<void>;
  notify: (s: string) => void;
}) {
  const [status, setStatus] = useState("all"),
    [search, setSearch] = useState(""),
    [busy, setBusy] = useState(""),
    [detail, setDetail] = useState<Alert | null>(null);
  useEffect(() => {
    if (!detail) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDetail(null);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [detail]);
  const filtered = data.alerts.filter(
    (a) =>
      (status === "all" || a.status === status) &&
      `${a.machine_name} ${a.machine_id} ${a.message}`
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  async function action(a: Alert, kind: string) {
    setBusy(a.id);
    try {
      await api(`/alerts/${a.id}/${kind}`, "POST");
      await refresh();
      notify(`Alert ${kind === "resolve" ? "resolved" : "acknowledged"}.`);
    } catch (e) {
      notify(String(e));
    } finally {
      setBusy("");
    }
  }
  return (
    <>
      <div className="stats">
        <Stat
          label="Active"
          value={data.alerts.filter((a) => a.status === "active").length}
        />
        <Stat
          label="Acknowledged"
          value={data.alerts.filter((a) => a.status === "acknowledged").length}
        />
        <Stat
          label="Resolved"
          value={data.alerts.filter((a) => a.status === "resolved").length}
        />
        <Stat
          label="Webhook delivered"
          value={
            data.alerts.filter((a) =>
              ["delivered", "success"].includes(a.delivery_status),
            ).length
          }
        />
      </div>
      <div className="toolbar">
        <input
          aria-label="Search alerts"
          placeholder="Search alerts…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select
          aria-label="Filter alerts"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          {["all", "active", "acknowledged", "resolved"].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <a className="button" href="/api/reports/alerts">
          <Download size={15} />
          Export CSV
        </a>
      </div>
      <Panel
        title="Alert history"
        subtitle="Persistent alerts and genuine HTTP delivery status"
      >
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Equipment / alert</th>
                <th>Risk</th>
                <th>Status</th>
                <th>Webhook</th>
                <th>Triggered</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((a) => (
                <tr key={a.id}>
                  <td>
                    <button
                      className="text-button equipment-name"
                      onClick={() => {
                        void api<Alert>(`/alerts/${a.id}`)
                          .then(setDetail)
                          .catch((e) => notify(String(e)));
                      }}
                    >
                      {a.machine_name}
                      <small>
                        {a.machine_id} · {a.severity}
                      </small>
                    </button>
                  </td>
                  <td>{percent(a.probability ?? a.failure_probability)}</td>
                  <td>
                    <Badge status={a.status} />
                  </td>
                  <td>
                    <Badge status={a.delivery_status ?? "pending"} />
                  </td>
                  <td>{time(a.timestamp)}</td>
                  <td>
                    <div className="actions">
                      {a.status === "active" && (
                        <button
                          disabled={busy === a.id}
                          onClick={() => void action(a, "acknowledge")}
                        >
                          <Check size={14} />
                          Acknowledge
                        </button>
                      )}
                      {a.status !== "resolved" && (
                        <button
                          disabled={busy === a.id}
                          onClick={() => void action(a, "resolve")}
                        >
                          Resolve
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!filtered.length && (
          <Empty text="No alerts match this view. Alerts appear automatically when model risk crosses the configured threshold." />
        )}
      </Panel>
      {detail && (
        <div className="modal-backdrop" onClick={() => setDetail(null)}>
          <section
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-label="Alert details"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="spread">
              <h2>Alert details</h2>
              <button onClick={() => setDetail(null)}>Close</button>
            </div>
            <p>{detail.message}</p>
            <dl className="key-values">
              {Object.entries(detail).map(([k, v]) => (
                <div key={k}>
                  <dt>{k.replaceAll("_", " ")}</dt>
                  <dd>
                    {typeof v === "object" ? JSON.stringify(v) : String(v)}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        </div>
      )}
    </>
  );
}
export function Monitor({
  data,
  history,
}: {
  data: Snapshot;
  history: Record<string, unknown>[];
}) {
  const [machine, setMachine] = useState("all"),
    [paused, setPaused] = useState(false),
    [frozen, setFrozen] = useState(history);
  useEffect(() => {
    if (!paused) setFrozen(history);
  }, [history, paused]);
  const selected =
    data.machines.find((m) => m.machine_id === machine) ?? data.machines[0];
  const records = frozen.filter(
    (r) => machine === "all" || r.machine_id === machine,
  );
  return (
    <>
      <div className="toolbar">
        <select
          aria-label="Monitor equipment"
          value={machine}
          onChange={(e) => setMachine(e.target.value)}
        >
          <option value="all">All equipment</option>
          {data.machines.map((m) => (
            <option key={m.machine_id} value={m.machine_id}>
              {m.name}
            </option>
          ))}
        </select>
        <button onClick={() => setPaused(!paused)}>
          {paused ? <Play size={15} /> : <Pause size={15} />}{" "}
          {paused ? "Resume" : "Pause"} visualization
        </button>
        <span className="muted">
          Ingestion continues while charts are paused.
        </span>
      </div>
      <div className="stats">
        <Stat
          label="Processing rate"
          value={`${Number(data.metrics.throughput ?? 0).toFixed(1)} /s`}
        />
        <Stat
          label="Queue depth"
          value={String(data.metrics.queue_depth ?? 0)}
        />
        <Stat
          label="Missing readings"
          value={percent(Number(data.metrics.missing_rate ?? 0))}
        />
        <Stat label="Latest timestamp" value={time(selected?.last_seen)} />
      </div>
      <div className="two-columns">
        {sensors.map(([key, label, unit]) => (
          <Panel
            title={label}
            subtitle={`${unit} · ${machine === "all" ? "Fleet event stream" : selected?.name}`}
            key={key}
          >
            <Trend data={records} dataKey={key} height={170} color="#06b6d4" />
          </Panel>
        ))}
      </div>
      <Panel
        title="Incoming sensor events"
        subtitle="Bounded visualization buffer · latest 30 readings"
      >
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Equipment</th>
                {sensors.map(([k, label]) => (
                  <th key={k}>{label}</th>
                ))}
                <th>Data quality</th>
              </tr>
            </thead>
            <tbody>
              {records
                .slice(-30)
                .reverse()
                .map((r, i) => (
                  <tr key={i}>
                    <td>{String(r.time)}</td>
                    <td className="mono">{String(r.machine_id)}</td>
                    {sensors.map(([k]) => (
                      <td key={k}>
                        {r[k] == null ? "Missing" : Number(r[k]).toFixed(1)}
                      </td>
                    ))}
                    <td>
                      {sensors.some(([k]) => r[k] == null)
                        ? "Missing sensors"
                        : "Valid readings"}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {!records.length && <Empty />}
      </Panel>
    </>
  );
}
export function Quality({
  data,
  connected,
}: {
  data: Snapshot;
  connected: boolean;
}) {
  return (
    <>
      <div className="stats">
        <Stat
          label="Missing data rate"
          value={percent(Number(data.metrics.missing_rate ?? 0))}
        />
        <Stat
          label="Invalid events"
          value={String(data.metrics.invalid_events ?? 0)}
        />
        <Stat
          label="Duplicate events"
          value={String(data.metrics.duplicate_events ?? 0)}
        />
        <Stat
          label="Out-of-order events"
          value={String(data.metrics.out_of_order_events ?? 0)}
        />
      </div>
      <div className="two-columns">
        <Panel title="Service diagnostics">
          <dl className="key-values">
            {Object.entries({
              ...data.metrics,
              websocket: connected ? "connected" : "reconnecting",
              stale_equipment: data.machines.filter((m) =>
                ["stale", "offline", "stale_sensor_data"].includes(m.status),
              ).length,
            }).map(([k, v]) => (
              <div key={k}>
                <dt>{k.replaceAll("_", " ")}</dt>
                <dd>
                  {typeof v === "number"
                    ? v.toLocaleString(undefined, { maximumFractionDigits: 3 })
                    : String(v)}
                </dd>
              </div>
            ))}
          </dl>
        </Panel>
        <Panel
          title="Sensor drift warnings"
          subtitle="Distribution changes relative to training data; not proof of hardware failure."
        >
          {data.drift.length ? (
            <div className="simple-list">
              {data.drift.slice(0, 30).map((d, i) => (
                <div key={i}>
                  <span>
                    {String(d.machine_id)} · {String(d.sensor ?? d.metric)}
                  </span>
                  <Badge status={String(d.severity ?? "warning")} />
                  <small>
                    {time(String(d.timestamp))} ·{" "}
                    {String(
                      d.message ?? d.score ?? "Distribution shift detected",
                    )}
                  </small>
                </div>
              ))}
            </div>
          ) : (
            <Empty text="No drift detected yet. Detection requires enough recent sensor observations." />
          )}
        </Panel>
      </div>
      <Panel
        title="Data quality event log"
        subtitle="Validation, missing sensor and event ordering issues recorded by the pipeline."
      >
        {Array.isArray(data.data_quality.events) &&
        data.data_quality.events.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Equipment</th>
                  <th>Issue</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {(data.data_quality.events as Record<string, unknown>[])
                  .slice(0, 30)
                  .map((event, i) => (
                    <tr key={i}>
                      <td>{time(String(event.timestamp))}</td>
                      <td className="mono">
                        {String(event.machine_id ?? "—")}
                      </td>
                      <td>
                        {String(
                          event.issue ??
                            event.kind ??
                            event.type ??
                            event.reason ??
                            "Data quality event",
                        )}
                      </td>
                      <td className="wrap-cell">
                        {String(
                          event.message ??
                            event.details ??
                            event.sensor ??
                            "Inspect recorded payload",
                        )}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty text="No data quality issues recorded." />
        )}
      </Panel>
    </>
  );
}
const scenarios = [
  "normal",
  "overheating",
  "vibration",
  "pressure",
  "overload",
  "electrical",
  "lubrication",
  "multiple",
  "missing",
  "drift",
  "spikes",
  "failure",
  "recovery",
  "high_velocity",
];
export function Settings({
  data,
  refresh,
  notify,
}: {
  data: Snapshot;
  refresh: () => Promise<void>;
  notify: (s: string) => void;
}) {
  const [threshold, setThreshold] = useState(data.settings.threshold),
    [cooldown, setCooldown] = useState(data.settings.cooldown),
    [speed, setSpeed] = useState(data.settings.simulation_speed),
    [machine, setMachine] = useState(data.machines[0]?.machine_id ?? "MCH-001"),
    [scenario, setScenario] = useState("overheating"),
    [busy, setBusy] = useState(false),
    [status, setStatus] = useState<Record<string, unknown>>({});
  useEffect(() => {
    void api<Record<string, unknown>>("/simulation/status")
      .then(setStatus)
      .catch(() => {});
  }, [data.settings]);
  async function run(path: string, body?: unknown, method = "POST") {
    setBusy(true);
    try {
      await api(path, method, body);
      await refresh();
      setStatus(await api<Record<string, unknown>>("/simulation/status"));
      notify("Changes applied successfully.");
    } catch (e) {
      notify(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="notice">
        Simulation controls affect virtual equipment only. This is a simulated
        industrial environment.
      </div>
      <div className="two-columns">
        <Panel
          title="Alert policy"
          subtitle="Changes persist and apply to subsequent predictions."
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void run(
                "/settings",
                { threshold, cooldown, simulation_speed: speed },
                "PATCH",
              );
            }}
          >
            <label>
              Failure probability threshold{" "}
              <strong>{percent(threshold)}</strong>
              <input
                aria-label="Alert threshold"
                type="range"
                min="0.41"
                max="0.99"
                step="0.01"
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value))}
              />
            </label>
            <p className="muted">
              Healthy below 40%. Warning from 40% through the alert threshold.
              Critical above the threshold.
            </p>
            <label>
              Alert cooldown (seconds)
              <input
                aria-label="Alert cooldown"
                type="number"
                min="0"
                max="86400"
                value={cooldown}
                onChange={(e) => setCooldown(Number(e.target.value))}
              />
            </label>
            <label>
              Simulation speed (readings / machine / second)
              <input
                aria-label="Simulation speed"
                type="number"
                min="0.1"
                max="100"
                step="0.1"
                value={speed}
                onChange={(e) => setSpeed(Number(e.target.value))}
              />
            </label>
            <button className="primary" disabled={busy} type="submit">
              Save settings
            </button>
          </form>
        </Panel>
        <Panel
          title="Scenario laboratory"
          subtitle="Repeatable sensor conditions; predictions always come from the trained model."
        >
          <label>
            Selected equipment
            <select
              aria-label="Simulation equipment"
              value={machine}
              onChange={(e) => setMachine(e.target.value)}
            >
              {data.machines.map((m) => (
                <option key={m.machine_id} value={m.machine_id}>
                  {m.machine_id} · {m.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Failure scenario
            <select
              aria-label="Simulation scenario"
              value={scenario}
              onChange={(e) => setScenario(e.target.value)}
            >
              {scenarios.map((s) => (
                <option key={s} value={s}>
                  {s.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
          <div className="actions">
            <button
              className="primary"
              disabled={busy}
              onClick={() =>
                void run("/simulation/scenario", {
                  machine_id: machine,
                  scenario,
                })
              }
            >
              Apply scenario
            </button>
            <button
              disabled={busy}
              onClick={() =>
                void run("/simulation/scenario", {
                  machine_id: machine,
                  scenario: "recovery",
                })
              }
            >
              <RotateCcw size={14} />
              Restore health
            </button>
          </div>
          <div className="divider" />
          <div className="actions">
            <button
              disabled={busy}
              onClick={() => void run("/simulation/start")}
            >
              <Play size={14} />
              Start simulation
            </button>
            <button
              disabled={busy}
              onClick={() => void run("/simulation/stop")}
            >
              <Pause size={14} />
              Stop simulation
            </button>
            <button
              disabled={busy}
              onClick={() => void run("/simulation/reset")}
            >
              <RotateCcw size={14} />
              Reset scenarios
            </button>
          </div>
          <p className="muted">
            Reset restores simulator scenarios; persisted history remains
            available.
          </p>
          <dl className="key-values">
            <div>
              <dt>Simulation</dt>
              <dd>
                {status.running === undefined
                  ? "Checking…"
                  : status.running
                    ? "Running"
                    : "Stopped"}
              </dd>
            </div>
            <div>
              <dt>Readings per machine / second</dt>
              <dd>{String(status.speed ?? data.settings.simulation_speed)}</dd>
            </div>
            <div>
              <dt>Selected machine</dt>
              <dd>{machine}</dd>
            </div>
            <div>
              <dt>Current scenario</dt>
              <dd>
                {data.machines
                  .find((m) => m.machine_id === machine)
                  ?.scenario.replaceAll("_", " ") ?? "Unknown"}
              </dd>
            </div>
          </dl>
        </Panel>
      </div>
      <Panel
        title="Data exports"
        subtitle="Download actual persisted records for your assignment."
      >
        <div className="actions">
          <a className="button" href="/api/reports/sensors">
            <Download size={15} />
            Sensor readings CSV
          </a>
          <a className="button" href="/api/reports/alerts">
            <Download size={15} />
            Alert history CSV
          </a>
          <a
            className="button"
            href="http://127.0.0.1:8000/docs"
            target="_blank"
            rel="noreferrer"
          >
            Open API documentation
          </a>
        </div>
      </Panel>
    </>
  );
}
