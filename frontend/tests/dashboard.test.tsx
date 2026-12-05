import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import App from "../src/App";
import { api } from "../src/services/api";
import { useLive } from "../src/hooks/useLive";
import { Overview } from "../src/pages/Overview";
import { Equipment } from "../src/pages/Equipment";
import { Alerts, Settings, Monitor } from "../src/pages/Operations";
import type { Snapshot } from "../src/types";
vi.mock("../src/services/api", () => ({ api: vi.fn() }));
vi.mock("../src/hooks/useLive", () => ({ useLive: vi.fn() }));
vi.mock("recharts", () => ({
  ResponsiveContainer: ({ children }: { children: unknown }) => (
    <div>{children as React.ReactNode}</div>
  ),
  AreaChart: () => null,
  Area: () => null,
  XAxis: () => null,
  YAxis: () => null,
  CartesianGrid: () => null,
  Tooltip: () => null,
  ReferenceLine: () => null,
  BarChart: () => null,
  Bar: () => null,
}));
const data: Snapshot = {
  machines: [
    {
      id: "MCH-001",
      machine_id: "MCH-001",
      name: "Hydraulic Press",
      type: "press",
      status: "healthy",
      probability: 0.2,
      last_seen: new Date().toISOString(),
      sensors: {
        temperature: 65,
        vibration: 2,
        pressure: 100,
        rpm: 1500,
        voltage: 230,
        current: 10,
        lubrication_level: 85,
      },
      scenario: "normal",
      active_alerts: 0,
    },
    {
      id: "MCH-002",
      machine_id: "MCH-002",
      name: "Industrial Conveyor",
      type: "conveyor",
      status: "critical",
      probability: 0.85,
      last_seen: new Date().toISOString(),
      sensors: {},
      scenario: "overheating",
      active_alerts: 1,
    },
  ],
  alerts: [
    {
      id: "alert-1",
      machine_id: "MCH-002",
      machine_name: "Industrial Conveyor",
      probability: 0.85,
      failure_probability: 0.85,
      status: "active",
      severity: "critical",
      timestamp: new Date().toISOString(),
      delivery_status: "delivered",
      message: "Risk exceeded threshold",
    },
  ],
  metrics: {
    events_processed: 123,
    throughput: 10,
    queue_depth: 0,
    model_available: true,
    database_status: "ok",
  },
  settings: { threshold: 0.7, cooldown: 60, simulation_speed: 1 },
  drift: [],
  data_quality: {},
};
beforeEach(() => {
  cleanup();
  vi.clearAllMocks();
  location.hash = "";
  vi.mocked(api).mockResolvedValue({});
  vi.mocked(useLive).mockReturnValue({
    data,
    connected: true,
    error: "",
    refresh: vi.fn().mockResolvedValue(undefined),
  });
});
describe("dashboard", () => {
  it("renders backend equipment and real measured pipeline counts", () => {
    render(
      <Overview
        data={data}
        history={[]}
        onSelect={vi.fn()}
        onAlerts={vi.fn()}
      />,
    );
    expect(screen.getByText("123 events processed")).toBeInTheDocument();
    expect(screen.getAllByText("Industrial Conveyor").length).toBeGreaterThan(
      0,
    );
    expect(screen.getByText("Critical equipment")).toBeInTheDocument();
  });
  it("shows skeleton before snapshot arrives", () => {
    vi.mocked(useLive).mockReturnValue({
      data: null,
      connected: false,
      error: "",
      refresh: vi.fn(),
    });
    render(<App />);
    expect(screen.getByRole("status")).toHaveTextContent("Connecting");
  });
  it("shows connection errors and retry action", () => {
    vi.mocked(useLive).mockReturnValue({
      data: null,
      connected: false,
      error: "Connection refused",
      refresh: vi.fn(),
    });
    render(<App />);
    expect(screen.getByRole("alert")).toHaveTextContent("Connection refused");
    expect(screen.getByText("Retry")).toBeInTheDocument();
  });
  it("selects equipment through a table action", () => {
    const selected = vi.fn();
    render(<Equipment data={data} onSelect={selected} />);
    fireEvent.click(screen.getByText("Hydraulic Press"));
    expect(selected).toHaveBeenCalledWith("MCH-001");
  });
  it("filters equipment by search and changes view", () => {
    render(<Equipment data={data} onSelect={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Search equipment"), {
      target: { value: "conveyor" },
    });
    expect(screen.queryByText("Hydraulic Press")).not.toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Grid view"));
    expect(screen.getByText("Industrial Conveyor")).toBeInTheDocument();
  });
  it("updates displayed readings when the live snapshot changes", () => {
    const { rerender } = render(
      <Overview
        data={data}
        history={[]}
        onSelect={vi.fn()}
        onAlerts={vi.fn()}
      />,
    );
    rerender(
      <Overview
        data={{ ...data, metrics: { ...data.metrics, events_processed: 456 } }}
        history={[]}
        onSelect={vi.fn()}
        onAlerts={vi.fn()}
      />,
    );
    expect(screen.getByText("456 events processed")).toBeInTheDocument();
  });
  it("acknowledges an alert through the persistent backend action", async () => {
    const refresh = vi.fn().mockResolvedValue(undefined);
    render(<Alerts data={data} refresh={refresh} notify={vi.fn()} />);
    fireEvent.click(screen.getByText("Acknowledge"));
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/alerts/alert-1/acknowledge", "POST"),
    );
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });
  it("resolves an alert through the persistent backend action", async () => {
    render(
      <Alerts
        data={data}
        refresh={vi.fn().mockResolvedValue(undefined)}
        notify={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByText("Resolve"));
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/alerts/alert-1/resolve", "POST"),
    );
  });
  it("saves a configured alert threshold", async () => {
    render(
      <Settings
        data={data}
        refresh={vi.fn().mockResolvedValue(undefined)}
        notify={vi.fn()}
      />,
    );
    fireEvent.change(screen.getByLabelText("Alert threshold"), {
      target: { value: "0.8" },
    });
    fireEvent.click(screen.getByText("Save settings"));
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/settings", "PATCH", {
        threshold: 0.8,
        cooldown: 60,
        simulation_speed: 1,
      }),
    );
  });
  it("applies selected sensor scenario without changing probability locally", async () => {
    render(
      <Settings
        data={data}
        refresh={vi.fn().mockResolvedValue(undefined)}
        notify={vi.fn()}
      />,
    );
    fireEvent.change(screen.getByLabelText("Simulation scenario"), {
      target: { value: "drift" },
    });
    fireEvent.click(screen.getByText("Apply scenario"));
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/simulation/scenario", "POST", {
        machine_id: "MCH-001",
        scenario: "drift",
      }),
    );
  });
  it("pauses visualizations without a simulation API stop", () => {
    render(<Monitor data={data} history={[]} />);
    fireEvent.click(screen.getByText("Pause visualization"));
    expect(screen.getByText("Resume visualization")).toBeInTheDocument();
    expect(api).not.toHaveBeenCalled();
  });
});
