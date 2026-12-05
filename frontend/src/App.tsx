import { useEffect, useState } from "react";
import {
  Activity,
  LayoutDashboard,
  Factory,
  Radio,
  ChartNoAxesCombined,
  Bell,
  BrainCircuit,
  Database,
  Settings2,
  Menu,
  X,
  Info,
} from "lucide-react";
import { useLive } from "./hooks/useLive";
import { Overview } from "./pages/Overview";
import { Equipment, Details } from "./pages/Equipment";
import { Alerts, Monitor, Quality, Settings } from "./pages/Operations";
import { Analytics, Performance } from "./pages/Analytics";
import { time } from "./types";
const nav = [
  ["overview", "Overview", LayoutDashboard],
  ["equipment", "Equipment", Factory],
  ["monitor", "Live monitor", Radio],
  ["analytics", "Predictive analytics", ChartNoAxesCombined],
  ["alerts", "Alert center", Bell],
  ["performance", "Model performance", BrainCircuit],
  ["quality", "Data quality", Database],
  ["settings", "Settings", Settings2],
] as const;
const titles: Record<string, [string, string]> = {
  overview: [
    "Dashboard",
    "Live readings and predicted failure risk for the simulated machines.",
  ],
  equipment: [
    "Equipment management",
    "View machines, check their readings and open their history.",
  ],
  details: [
    "Equipment details",
    "Live sensors, historical trends and predictive maintenance context.",
  ],
  monitor: [
    "Live sensor monitor",
    "Watch the seven sensor readings as new data arrives.",
  ],
  analytics: [
    "Predictive analytics",
    "Compare the model's failure predictions for each machine.",
  ],
  alerts: [
    "Alert center",
    "Track threshold crossings, delivery and maintenance response.",
  ],
  performance: [
    "Model performance",
    "Random Forest results from the synthetic test dataset.",
  ],
  quality: [
    "Data quality & system health",
    "Understand the reliability of your sensors and streaming pipeline.",
  ],
  settings: [
    "Settings & simulation",
    "Configure alert policy and explore virtual equipment scenarios.",
  ],
};
export default function App() {
  const { data, connected, error, refresh } = useLive(),
    [page, setPage] = useState(location.hash.slice(1) || "overview"),
    [selected, setSelected] = useState("MCH-001"),
    [mobile, setMobile] = useState(false),
    [toast, setToast] = useState(""),
    [history, setHistory] = useState<Record<string, unknown>[]>([]),
    [fleetHistory, setFleetHistory] = useState<Record<string, unknown>[]>([]);
  useEffect(() => {
    const h = () => setPage(location.hash.slice(1) || "overview");
    window.addEventListener("hashchange", h);
    return () => window.removeEventListener("hashchange", h);
  }, []);
  useEffect(() => {
    const close = () => setMobile(false);
    window.addEventListener("resize", close);
    return () => window.removeEventListener("resize", close);
  }, []);
  useEffect(() => {
    if (!data) return;
    const rows = data.machines
      .filter((m) => m.last_seen)
      .map((m) => ({
        machine_id: m.machine_id,
        timestamp: m.last_seen,
        time: time(m.last_seen),
        probability: m.probability,
        ...m.sensors,
      }));
    setHistory((prev) =>
      [
        ...prev,
        ...rows.filter(
          (r) =>
            !prev.some(
              (p) =>
                p.machine_id === r.machine_id && p.timestamp === r.timestamp,
            ),
        ),
      ].slice(-600),
    );
    const valid = data.machines.filter((m) => m.probability != null);
    if (valid.length)
      setFleetHistory((prev) =>
        [
          ...prev,
          {
            time: time(new Date().toISOString()),
            probability:
              valid.reduce((s, m) => s + (m.probability ?? 0), 0) /
              valid.length,
          },
        ].slice(-120),
      );
  }, [data]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 5000);
    return () => clearTimeout(t);
  }, [toast]);
  function go(p: string) {
    setPage(p);
    location.hash = p;
    setMobile(false);
    window.scrollTo(0, 0);
  }
  function select(id: string) {
    setSelected(id);
    go("details");
  }
  const title = titles[page] ?? titles.overview;
  return (
    <div className="app">
      <aside className={mobile ? "sidebar open" : "sidebar"}>
        <a className="brand" href="#overview" onClick={() => go("overview")}>
          <Activity size={26} />
          <div>
            <strong>Predictive Maintenance</strong>
            <span>Sensor monitoring project</span>
          </div>
        </a>
        <button
          className="mobile-close icon-button"
          aria-label="Close menu"
          onClick={() => setMobile(false)}
        >
          <X size={20} />
        </button>
        <nav aria-label="Main navigation">
          {nav.map(([id, label, Icon]) => (
            <button
              key={id}
              className={
                page === id || (id === "equipment" && page === "details")
                  ? "nav-item active"
                  : "nav-item"
              }
              onClick={() => go(id)}
            >
              <Icon size={19} />
              <span>{label}</span>
              {id === "alerts" &&
                data &&
                data.alerts.filter((a) => a.status !== "resolved").length >
                  0 && (
                  <b>
                    {data.alerts.filter((a) => a.status !== "resolved").length}
                  </b>
                )}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="environment-dot" />
          <div>
            <strong>Academic demonstration</strong>
            <span>Synthetic sensor environment</span>
          </div>
        </div>
      </aside>
      {mobile && (
        <div className="sidebar-scrim" onClick={() => setMobile(false)} />
      )}
      <main className={page === "overview" ? "overview-page" : ""}>
        <header>
          <div className="heading-group">
            <button
              className="mobile-toggle icon-button"
              aria-label="Open menu"
              onClick={() => setMobile(true)}
            >
              <Menu size={21} />
            </button>
            <div className="header-title">
              <h1>{title[0]}</h1>
              {page === "overview" && (
                <span className="simulation-label">
                  <Info size={14} />
                  Simulated data
                </span>
              )}
            </div>
            <p>{title[1]}</p>
          </div>
          <div className="connection">
            <span
              className={
                connected ? "connection-dot" : "connection-dot disconnected"
              }
            />
            {connected ? "Live connection" : "Reconnecting"}
            <small>
              Updated{" "}
              {data
                ? time(data.machines.find((m) => m.last_seen)?.last_seen)
                : "—"}
            </small>
          </div>
        </header>
        <div className="content">
          {error && (
            <div className="error" role="alert">
              Backend connection unavailable. {error}{" "}
              <button
                onClick={() => void refresh().catch((e) => setToast(String(e)))}
              >
                Retry
              </button>
            </div>
          )}
          {!data ? (
            <div className="loading" role="status">
              <div className="skeleton-stats">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} />
                ))}
              </div>
              <div className="skeleton-chart" />
              <p>Connecting to the sensor pipeline…</p>
            </div>
          ) : (
            <>
              {page === "overview" && (
                <Overview
                  data={data}
                  history={fleetHistory}
                  onSelect={select}
                  onAlerts={() => go("alerts")}
                />
              )}
              {page === "equipment" && (
                <Equipment data={data} onSelect={select} />
              )}
              {page === "details" && (
                <Details
                  machine={data.machines.find((m) => m.machine_id === selected)}
                  data={data}
                />
              )}
              {page === "monitor" && <Monitor data={data} history={history} />}
              {page === "analytics" && (
                <Analytics
                  data={data}
                  history={fleetHistory}
                  onSelect={select}
                />
              )}
              {page === "alerts" && (
                <Alerts data={data} refresh={refresh} notify={setToast} />
              )}
              {page === "performance" && <Performance />}
              {page === "quality" && (
                <Quality data={data} connected={connected} />
              )}
              {page === "settings" && (
                <Settings data={data} refresh={refresh} notify={setToast} />
              )}
            </>
          )}
          <footer>
            Predictive Maintenance Project{" "}
            <span>
              24-hour prediction window · Synthetic data · Academic
              demonstration
            </span>
          </footer>
        </div>
      </main>
      {toast && (
        <div role="status" className="toast">
          <Info size={17} />
          {toast}
          <button
            aria-label="Dismiss notification"
            className="icon-button"
            onClick={() => setToast("")}
          >
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
