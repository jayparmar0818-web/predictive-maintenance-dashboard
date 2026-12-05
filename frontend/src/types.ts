export type Machine = {
  id: string;
  machine_id: string;
  name: string;
  type: string;
  status: string;
  probability: number | null;
  last_seen: string | null;
  sensors: Record<string, number | null>;
  scenario: string;
  active_alerts: number;
};
export type Alert = {
  id: string;
  machine_id: string;
  machine_name: string;
  probability: number;
  failure_probability: number;
  status: string;
  severity: string;
  timestamp: string;
  delivery_status: string;
  message: string;
};
export type Snapshot = {
  machines: Machine[];
  alerts: Alert[];
  metrics: Record<string, number | string | boolean>;
  settings: { threshold: number; cooldown: number; simulation_speed: number };
  drift: Record<string, unknown>[];
  data_quality: Record<string, unknown>;
};
export const sensors = [
  ["temperature", "Temperature", "°C"],
  ["vibration", "Vibration", "mm/s"],
  ["pressure", "Pressure", "PSI"],
  ["rpm", "Rotation speed", "RPM"],
  ["voltage", "Voltage", "V"],
  ["current", "Current", "A"],
  ["lubrication_level", "Lubrication", "%"],
] as const;
export const percent = (n: number | null | undefined) =>
  n == null || !Number.isFinite(n) ? "Unavailable" : `${(n * 100).toFixed(1)}%`;
export const time = (s: string | null | undefined) =>
  s
    ? new Date(s).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : "Awaiting data";
