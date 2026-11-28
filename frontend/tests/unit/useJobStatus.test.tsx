import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { JobStatus } from "@/api/types";
import { useJobStatus } from "@/lib/useJobStatus";

const job = (status: JobStatus["status"], error: string | null = null): JobStatus => ({
  job_id: "j1", kind: "resume_parse", status, resource_type: "resume", resource_id: "r1", error,
  created_at: "", updated_at: "",
});

async function flush() {
  await act(async () => {
    await Promise.resolve();
  });
}

describe("useJobStatus", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("is idle without a job id", () => {
    const fetcher = vi.fn();
    const { result } = renderHook(() => useJobStatus(null, { fetcher }));
    expect(result.current.state).toBe("idle");
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("polls every 1.5s until done and calls onDone once", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(job("queued")).mockResolvedValueOnce(job("processing")).mockResolvedValue(job("done"));
    const onDone = vi.fn();
    const { result } = renderHook(() => useJobStatus("j1", { fetcher, onDone }));
    await flush();
    expect(result.current.state).toBe("polling");
    expect(fetcher).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1499); });
    expect(fetcher).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(fetcher).toHaveBeenCalledTimes(2);
    await act(async () => { await vi.advanceTimersByTimeAsync(1500); });
    expect(result.current.state).toBe("done");
    expect(onDone).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(fetcher).toHaveBeenCalledTimes(3);
  });

  it("reports failure with the server's reason", async () => {
    const fetcher = vi.fn().mockResolvedValue(job("failed", "No selectable text found"));
    const { result } = renderHook(() => useJobStatus("j1", { fetcher }));
    await flush();
    expect(result.current.state).toBe("failed");
    expect(result.current.error).toBe("No selectable text found");
  });

  it("times out after 60s and can retry", async () => {
    const fetcher = vi.fn().mockResolvedValue(job("processing"));
    const { result } = renderHook(() => useJobStatus("j1", { fetcher }));
    await act(async () => { await vi.advanceTimersByTimeAsync(61_000); });
    expect(result.current.state).toBe("timeout");
    const calls = fetcher.mock.calls.length;
    expect(calls).toBeGreaterThanOrEqual(39);
    expect(calls).toBeLessThanOrEqual(41);
    fetcher.mockResolvedValue(job("done"));
    act(() => result.current.retry());
    await flush();
    expect(result.current.state).toBe("done");
  });

  it("surfaces network errors as a retryable error state", async () => {
    const fetcher = vi.fn().mockRejectedValueOnce(new Error("Cannot reach the server")).mockResolvedValue(job("done"));
    const { result } = renderHook(() => useJobStatus("j1", { fetcher }));
    await flush();
    expect(result.current.state).toBe("error");
    expect(result.current.error).toBe("Cannot reach the server");
    act(() => result.current.retry());
    await flush();
    expect(result.current.state).toBe("done");
  });

  it("stops polling on unmount", async () => {
    const fetcher = vi.fn().mockResolvedValue(job("processing"));
    const { unmount } = renderHook(() => useJobStatus("j1", { fetcher }));
    await flush();
    unmount();
    await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
});
