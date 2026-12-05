import type { ReactNode } from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";
export function Panel({
  title,
  subtitle,
  children,
  action,
  className = "",
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
export function Badge({ status }: { status: string }) {
  return (
    <span className={`badge ${status.toLowerCase().replaceAll(" ", "_")}`}>
      <i />
      {status.replaceAll("_", " ")}
    </span>
  );
}
export function Stat({
  label,
  value,
  hint,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
}) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
      {hint && <small>{hint}</small>}
    </div>
  );
}
export function Empty({
  text = "No records yet. New events will appear here.",
}: {
  text?: string;
}) {
  return <div className="empty">{text}</div>;
}
export function Trend({
  data,
  dataKey = "probability",
  color = "#3b82f6",
  threshold,
  height = 240,
}: {
  data: Record<string, unknown>[];
  dataKey?: string;
  color?: string;
  threshold?: number;
  height?: number;
}) {
  if (!data.length) return <Empty text="Collecting live history…" />;
  return (
    <div style={{ height, width: "100%", minWidth: 0 }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={data}
          margin={{ top: 12, right: 18, bottom: 0, left: -15 }}
        >
          <defs>
            <linearGradient id={`g-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.22} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid
            stroke="#e0e4e9"
            vertical={false}
            strokeDasharray="3 5"
          />
          <XAxis
            dataKey="time"
            tick={{ fill: "#647080", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            minTickGap={45}
          />
          <YAxis
            tick={{ fill: "#647080", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            domain={threshold !== undefined ? [0, 1] : ["auto", "auto"]}
            tickFormatter={(n) =>
              threshold !== undefined
                ? `${Math.round(n * 100)}%`
                : Number(n).toFixed(0)
            }
          />
          <Tooltip
            contentStyle={{
              background: "#ffffff",
              border: "1px solid #e0e4e9",
              borderRadius: 8,
              color: "#263238",
            }}
            formatter={(v) =>
              typeof v === "number" ? v.toFixed(3) : String(v)
            }
          />
          {threshold !== undefined && (
            <ReferenceLine
              y={threshold}
              stroke="#f59e0b"
              strokeDasharray="5 5"
            />
          )}
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={2}
            fill={`url(#g-${dataKey})`}
            connectNulls={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
