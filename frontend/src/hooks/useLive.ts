import { useEffect, useRef, useState } from "react";
import type { Snapshot } from "../types";
import { api } from "../services/api";
export function useLive() {
  const [data, setData] = useState<Snapshot | null>(null),
    [connected, setConnected] = useState(false),
    [error, setError] = useState("");
  const latest = useRef<Snapshot | null>(null);
  useEffect(() => {
    let stopped = false,
      socket: WebSocket | undefined,
      retry: ReturnType<typeof setTimeout>,
      attempt = 0,
      lastMessage = Date.now();
    async function snapshot() {
      try {
        const d = await api<Snapshot>("/snapshot");
        if (!stopped) {
          latest.current = d;
          setData(d);
          setError("");
        }
      } catch (e) {
        if (!stopped) setError(String(e));
      }
    }
    void snapshot();
    function connect() {
      socket = new WebSocket(
        `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/live`,
      );
      socket.onopen = () => {
        if (stopped) return;
        attempt = 0;
        lastMessage = Date.now();
        setConnected(true);
        setError("");
        void snapshot();
      };
      socket.onmessage = (e) => {
        if (stopped) return;
        lastMessage = Date.now();
        try {
          const d = JSON.parse(e.data);
          if (d.type === "snapshot" || d.machines) latest.current = d;
        } catch {
          /* Ignore heartbeats without JSON. */
        }
      };
      socket.onclose = () => {
        if (stopped) return;
        setConnected(false);
        if (!stopped)
          retry = setTimeout(connect, Math.min(30000, 1000 * 2 ** attempt++));
      };
      socket.onerror = () => socket?.close();
    }
    connect();
    const render = setInterval(() => {
      if (latest.current) setData(latest.current);
    }, 750);
    const heartbeat = setInterval(() => {
      if (socket?.readyState === WebSocket.OPEN) {
        if (Date.now() - lastMessage > 30000) socket.close();
        else socket.send("ping");
      }
    }, 15000);
    const fallback = setInterval(() => {
      if (socket?.readyState !== WebSocket.OPEN) void snapshot();
    }, 5000);
    return () => {
      stopped = true;
      clearTimeout(retry);
      clearInterval(render);
      clearInterval(heartbeat);
      clearInterval(fallback);
      socket?.close();
    };
  }, []);
  return {
    data,
    connected,
    error,
    refresh: async () => {
      const d = await api<Snapshot>("/snapshot");
      latest.current = d;
      setData(d);
    },
  };
}
