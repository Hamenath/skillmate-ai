import { CheckCircle2, Loader2, RefreshCw, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { UseJobStatusResult } from "@/lib/useJobStatus";

const STATUS_TEXT: Record<string, string> = {
  queued: "Queued — waiting for a worker…",
  processing: "Working on it…",
  done: "Done",
  failed: "Failed",
};

/** Skeleton + live status for an async job, with a retry button on timeout or error. */
export function JobProgress({ poll, label, onRetry }: { poll: UseJobStatusResult; label: string; onRetry?: () => void }) {
  const { state, job, error, elapsedMs, retry } = poll;
  if (state === "idle") return null;
  const status = job?.status ?? "queued";
  return (
    <Card aria-live="polite" data-testid="job-progress" data-state={state}>
      <CardContent className="space-y-3 p-5">
        <div className="flex items-center gap-2 font-medium">
          {state === "polling" && <Loader2 className="h-5 w-5 animate-spin text-primary" aria-hidden />}
          {state === "done" && <CheckCircle2 className="h-5 w-5 text-success" aria-hidden />}
          {(state === "failed" || state === "error" || state === "timeout") && <XCircle className="h-5 w-5 text-destructive" aria-hidden />}
          <span>
            {label}: {state === "timeout" ? "this is taking longer than expected" : state === "error" ? "connection problem" : STATUS_TEXT[status]}
          </span>
        </div>
        {state === "polling" && (
          <>
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-4 w-1/2" />
            <p className="text-xs text-muted-foreground">Checking every 1.5 s · {Math.round(elapsedMs / 1000)} s elapsed</p>
          </>
        )}
        {(state === "failed" || state === "error") && error && <p className="text-sm text-destructive">{error}</p>}
        {(state === "timeout" || state === "error" || state === "failed") && (
          <Button variant="outline" size="sm" onClick={onRetry ?? retry}>
            <RefreshCw /> {state === "failed" ? "Try again" : "Check again"}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
