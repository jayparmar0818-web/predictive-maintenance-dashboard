import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, renderHook } from "@testing-library/react";
import { useLive } from "../src/hooks/useLive";
import { api } from "../src/services/api";
vi.mock("../src/services/api", () => ({ api: vi.fn() }));
class FakeSocket {
  static OPEN = 1;
  static instances: FakeSocket[] = [];
  readyState = 0;
  onopen: () => void = () => {};
  onmessage: (event: { data: string }) => void = () => {};
  onclose: () => void = () => {};
  onerror: () => void = () => {};
  send = vi.fn();
  close = vi.fn(() => {
    this.readyState = 3;
    this.onclose();
  });
  constructor(public url: string) {
    FakeSocket.instances.push(this);
  }
  open() {
    this.readyState = 1;
    this.onopen();
  }
}
const snapshot = {
  type: "snapshot",
  machines: [],
  alerts: [],
  metrics: { events_processed: 10 },
  settings: { threshold: 0.7, cooldown: 60, simulation_speed: 1 },
  drift: [],
  data_quality: {},
};
beforeEach(() => {
  vi.useFakeTimers();
  FakeSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.mocked(api).mockReset().mockResolvedValue(snapshot);
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
describe("live connection lifecycle", () => {
  it("fetches an initial snapshot before the stream connects", async () => {
    const hook = renderHook(() => useLive());
    await act(async () => {
      await Promise.resolve();
    });
    expect(api).toHaveBeenCalledWith("/snapshot");
    expect(hook.result.current.data?.metrics.events_processed).toBe(10);
    expect(hook.result.current.connected).toBe(false);
  });
  it("renders actual WebSocket updates at bounded intervals", async () => {
    const hook = renderHook(() => useLive());
    await act(async () => {
      await Promise.resolve();
      FakeSocket.instances[0].open();
      await Promise.resolve();
    });
    act(() => {
      FakeSocket.instances[0].onmessage({
        data: JSON.stringify({
          ...snapshot,
          metrics: { events_processed: 25 },
        }),
      });
    });
    expect(hook.result.current.data?.metrics.events_processed).toBe(10);
    act(() => vi.advanceTimersByTime(750));
    expect(hook.result.current.data?.metrics.events_processed).toBe(25);
    expect(hook.result.current.connected).toBe(true);
  });
  it("reconnects after connection loss with exponential backoff", () => {
    renderHook(() => useLive());
    act(() => FakeSocket.instances[0].close());
    act(() => vi.advanceTimersByTime(999));
    expect(FakeSocket.instances).toHaveLength(1);
    act(() => vi.advanceTimersByTime(1));
    expect(FakeSocket.instances).toHaveLength(2);
    act(() => FakeSocket.instances[1].close());
    act(() => vi.advanceTimersByTime(1999));
    expect(FakeSocket.instances).toHaveLength(2);
    act(() => vi.advanceTimersByTime(1));
    expect(FakeSocket.instances).toHaveLength(3);
  });
  it("sends heartbeat and closes the connection on unmount", async () => {
    const hook = renderHook(() => useLive());
    await act(async () => {
      FakeSocket.instances[0].open();
      await Promise.resolve();
    });
    act(() => vi.advanceTimersByTime(15000));
    expect(FakeSocket.instances[0].send).toHaveBeenCalledWith("ping");
    hook.unmount();
    expect(FakeSocket.instances[0].close).toHaveBeenCalled();
  });
});
