import { X } from "lucide-react";
import { useToasts } from "@/lib/toast";
import { cn } from "@/lib/utils";

export function Toaster() {
  const { toasts, dismiss } = useToasts();
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2" aria-live="polite">
      {toasts.map((t) => (
        <div
          key={t.id}
          role="status"
          className={cn(
            "pointer-events-auto flex items-start justify-between gap-3 rounded-md border bg-background p-3 text-sm shadow-lg",
            t.tone === "error" && "border-destructive/60",
            t.tone === "success" && "border-success/60",
          )}
        >
          <span>{t.title}</span>
          <button onClick={() => dismiss(t.id)} aria-label="Dismiss notification" className="rounded p-0.5 hover:bg-accent">
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
}
