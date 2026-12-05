import { useEffect, useState } from "react";
import { ArrowUpRight, Grid2X2, List, Search } from "lucide-react";
import { Badge, Empty, Panel, Stat, Trend } from "../components/Primitives";
import { api } from "../services/api";
import { percent, sensors, time, type Machine, type Snapshot } from "../types";
export function Equipment({
  data,
  onSelect,
}: {
  data: Snapshot;
  onSelect: (id: string) => void;
}) {
  const [search, setSearch] = useState(""),
    [status, setStatus] = useState("all"),
    [grid, setGrid] = useState(false),
    [sort, setSort] = useState("name");
  const machines = data.machines
    .filter(
      (m) =>
        `${m.name} ${m.machine_id}`
          .toLowerCase()
          .includes(search.toLowerCase()) &&
        (status === "all" || m.status === status),
    )
    .sort((a, b) =>
      sort === "risk"
        ? (b.probability ?? -1) - (a.probability ?? -1)
        : a.name.localeCompare(b.name),
    );
  return (
    <>
      <div className="toolbar">
        <label className="search">
          <Search size={16} />
          <input
            aria-label="Search equipment"
            placeholder="Search equipment…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <select
          aria-label="Filter status"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          <option value="all">All statuses</option>
          {[...new Set(data.machines.map((m) => m.status))].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select
          aria-label="Sort equipment"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="risk">Highest risk first</option>
          <option value="name">Name A–Z</option>
        </select>
        <button
          aria-label="Table view"
          className={!grid ? "selected" : ""}
          onClick={() => setGrid(false)}
        >
          <List size={16} />
        </button>
        <button
          aria-label="Grid view"
          className={grid ? "selected" : ""}
          onClick={() => setGrid(true)}
        >
          <Grid2X2 size={16} />
        </button>
      </div>
      {grid ? (
        <div className="equipment-grid">
          {machines.map((m) => (
            <button
              className="machine-card"
              key={m.machine_id}
              onClick={() => onSelect(m.machine_id)}
            >
              <div className="spread">
                <span className="mono">{m.machine_id}</span>
                <ArrowUpRight size={16} />
              </div>
              <h2>{m.name}</h2>
              <Badge status={m.status} />
              <div className="spread">
                <span>24h failure risk</span>
                <strong>{percent(m.probability)}</strong>
              </div>
              <div className="risk-track">
                <i style={{ width: `${(m.probability ?? 0) * 100}%` }} />
              </div>
              <small>Last reading {time(m.last_seen)}</small>
            </button>
          ))}
        </div>
      ) : (
        <EquipmentTable machines={machines} onSelect={onSelect} />
      )}
    </>
  );
}
export function EquipmentTable({
  machines,
  onSelect,
}: {
  machines: Machine[];
  onSelect: (id: string) => void;
}) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Equipment</th>
            <th>Status</th>
            <th>24h failure risk</th>
            <th>Last reading</th>
            <th>Alerts</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {machines.map((m) => (
            <tr key={m.machine_id}>
              <td>
                <button
                  className="text-button equipment-name"
                  onClick={() => onSelect(m.machine_id)}
                >
                  {m.name}
                  <small>
                    {m.machine_id} · {m.type}
                  </small>
                </button>
              </td>
              <td>
                <Badge status={m.status} />
              </td>
              <td>
                <strong
                  className={m.status === "critical" ? "danger-text" : ""}
                >
                  {percent(m.probability)}
                </strong>
                <div className="risk-track small">
                  <i
                    style={{
                      width: `${(m.probability ?? 0) * 100}%`,
                      background:
                        m.status === "critical"
                          ? "#ef4444"
                          : m.status === "warning"
                            ? "#f59e0b"
                            : "#3b82f6",
                    }}
                  />
                </div>
              </td>
              <td>
                {time(m.last_seen)}
                <small>
                  {m.last_seen
                    ? `${Math.max(0, Math.round((Date.now() - new Date(m.last_seen).getTime()) / 1000))}s ago`
                    : "No data"}
                </small>
              </td>
              <td>{m.active_alerts}</td>
              <td>
                <button
                  aria-label={`View ${m.name}`}
                  className="icon-button"
                  onClick={() => onSelect(m.machine_id)}
                >
                  <ArrowUpRight size={17} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!machines.length && <Empty text="No equipment matches your filters." />}
    </div>
  );
}
export function Details({
  machine,
  data,
}: {
  machine: Machine | undefined;
  data: Snapshot;
}) {
  const [range, setRange] = useState("1"),
    [history, setHistory] = useState<Record<string, unknown>[]>([]),
    [error, setError] = useState("");
  const [importance, setImportance] = useState<
    { feature: string; importance: number }[]
  >([]);
  useEffect(() => {
    void api<{ feature: string; importance: number }[]>(
      "/model/feature-importance",
    )
      .then(setImportance)
      .catch(() => {});
  }, []);
  useEffect(() => {
    if (!machine) return;
    let stopped = false;
    async function load() {
      try {
        const h = await api<Record<string, unknown>[]>(
          `/machines/${machine!.machine_id}/history?hours=${range}&limit=240`,
        );
        if (!stopped) {
          setHistory(h.map((r) => ({ ...r, time: time(String(r.timestamp)) })));
          setError("");
        }
      } catch (e) {
        setError(String(e));
      }
    }
    void load();
    const t = setInterval(load, 5000);
    return () => {
      stopped = true;
      clearInterval(t);
    };
  }, [machine?.machine_id, range]);
  if (!machine)
    return (
      <Empty text="Select equipment to inspect its sensors and predictions." />
    );
  return (
    <>
      <div className="detail-header">
        <div>
          <span className="mono">{machine.machine_id}</span>
          <h2>{machine.name}</h2>
          <p>
            {machine.type} · Scenario: {machine.scenario.replaceAll("_", " ")} ·
            Last reading {time(machine.last_seen)}
          </p>
        </div>
        <Badge status={machine.status} />
      </div>
      <div className="stats">
        <div className="stat gauge-stat">
          <span>Predicted failure within 24h</span>
          <div
            className="risk-gauge"
            role="meter"
            aria-label="24-hour failure risk"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={
              machine.probability == null
                ? undefined
                : machine.probability * 100
            }
            style={{
              background: `conic-gradient(${machine.status === "critical" ? "#ef4444" : "#3b82f6"} ${(machine.probability ?? 0) * 100}%,#233249 0)`,
            }}
          >
            <strong>{percent(machine.probability)}</strong>
          </div>
          <small>Estimated model probability</small>
        </div>
        <Stat label="Active alerts" value={machine.active_alerts} />
        <Stat
          label="Data freshness"
          value={
            machine.last_seen
              ? `${Math.max(0, Math.round((Date.now() - new Date(machine.last_seen).getTime()) / 1000))}s`
              : "No data"
          }
        />
        <Stat
          label="Operational state"
          value={machine.status.replaceAll("_", " ")}
        />
      </div>
      <div className="sensor-grid">
        {sensors.map(([key, label, unit]) => (
          <div className="sensor-card" key={key}>
            <span>{label}</span>
            <strong>
              {machine.sensors?.[key] == null
                ? "Missing"
                : Number(machine.sensors[key]).toFixed(1)}{" "}
              <small>{unit}</small>
            </strong>
          </div>
        ))}
      </div>
      {error && <div className="error">{error}</div>}
      <Panel
        title="Failure probability trend"
        subtitle="Model inference · next 24 hours · latest 240 samples in selected range"
        action={
          <select
            aria-label="History range"
            value={range}
            onChange={(e) => setRange(e.target.value)}
          >
            <option value="1">Last hour</option>
            <option value="6">Last 6 hours</option>
            <option value="24">Last 24 hours</option>
          </select>
        }
      >
        <Trend data={history} threshold={data.settings.threshold} />
      </Panel>
      <div className="two-columns">
        {sensors.map(([key, label, unit]) => (
          <Panel key={key} title={label} subtitle={unit}>
            <Trend
              data={history.map((r) => ({
                ...r,
                ...((r.sensors as object) ?? {}),
              }))}
              dataKey={key}
              height={170}
            />
          </Panel>
        ))}
      </div>
      <Panel
        title="Rule-based maintenance suggestions"
        subtitle="Sensor conditions support inspection decisions; these are not model explanations."
      >
        <ul className="recommendations">
          {Number(machine.sensors.temperature) > 85 && (
            <li>
              Inspect the cooling circuit and ventilation for elevated
              temperature.
            </li>
          )}
          {Number(machine.sensors.vibration) > 5 && (
            <li>Check shaft alignment, bearings and mounting bolts.</li>
          )}
          {Number(machine.sensors.lubrication_level) < 40 && (
            <li>
              Inspect lubrication supply and replenish according to manufacturer
              guidance.
            </li>
          )}
          <li>
            Review recent trends, missing data and operating conditions before
            scheduling maintenance.
          </li>
        </ul>
      </Panel>
      <Panel
        title="Model feature context"
        subtitle="Global training importance, not a definitive explanation of this individual prediction."
      >
        <div className="feature-context">
          {importance.slice(0, 5).map((row) => (
            <div key={row.feature}>
              <span>{row.feature.replaceAll("_", " ")}</span>
              <strong>{percent(row.importance)}</strong>
            </div>
          ))}
        </div>
        {!importance.length && (
          <Empty text="Model feature importance unavailable." />
        )}
      </Panel>
      <Panel title="Equipment alerts">
        <div className="simple-list">
          {data.alerts
            .filter((a) => a.machine_id === machine.machine_id)
            .map((a) => (
              <div key={a.id}>
                <span>{a.message}</span>
                <Badge status={a.status} />
                <small>{time(a.timestamp)}</small>
              </div>
            ))}
        </div>
        {!data.alerts.some((a) => a.machine_id === machine.machine_id) && (
          <Empty text="No alerts recorded for this equipment." />
        )}
      </Panel>
    </>
  );
}
