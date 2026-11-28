import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/api/client";
import type { JobStatus } from "@/api/types";

export type PollState = "idle" | "polling" | "done" | "failed" | "timeout" | "error";

export interface UseJobStatusOptions {
  intervalMs?: number;
  timeoutMs?: number;
  fetcher?: (jobId: string) => Promise<JobStatus>;
  onDone?: (job: JobStatus) => void;
}

export interface UseJobStatusResult {
  state: PollState;
  job: JobStatus | null;
  error: string | null;
  elapsedMs: number;
  retry: () => void;
}

const defaultFetcher = (id: string) => api<JobStatus>(`/jobs/status/${id}`);

/** Poll an async job every `intervalMs` (default 1.5 s) for at most `timeoutMs` (default 60 s). */
export function useJobStatus(jobId: string | null, opts: UseJobStatusOptions = {}): UseJobStatusResult {
  const { intervalMs = 1500, timeoutMs = 60_000, fetcher = defaultFetcher } = opts;
  const onDoneRef = useRef(opts.onDone);
  onDoneRef.current = opts.onDone;
  const [state, setState] = useState<PollState>("idle");
  const [job, setJob] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elapsedMs, setElapsed] = useState(0);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!jobId) {
      setState("idle");
      return;
    }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const started = Date.now();
    setState("polling");
    setError(null);
    setElapsed(0);

    const tick = async () => {
      try {
        const j = await fetcher(jobId);
        if (cancelled) return;
        setJob(j);
        if (j.status === "done") {
          setState("done");
          onDoneRef.current?.(j);
          return;
        }
        if (j.status === "failed") {
          setState("failed");
          setError(j.error ?? "The job failed");
          return;
        }
      } catch (e) {
        if (cancelled) return;
        setState("error");
        setError((e as Error).message);
        return;
      }
      const elapsed = Date.now() - started;
      setElapsed(elapsed);
      if (elapsed + intervalMs > timeoutMs) {
        setState("timeout");
        return;
      }
      timer = setTimeout(tick, intervalMs);
    };
    void tick();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [jobId, attempt, intervalMs, timeoutMs, fetcher]);

  const retry = useCallback(() => setAttempt((a) => a + 1), []);
  return { state, job, error, elapsedMs, retry };
}
