import { readinessBand } from "@/lib/gap";
import { cn } from "@/lib/utils";

const TONE: Record<string, string> = { success: "stroke-success", warning: "stroke-warning", destructive: "stroke-destructive" };

export function ReadinessRing({ value, size = 140, label = "Readiness" }: { value: number | null; size?: number; label?: string }) {
  const v = value === null ? 0 : Math.max(0, Math.min(100, value));
  const r = (size - 16) / 2;
  const c = 2 * Math.PI * r;
  const band = readinessBand(v);
  return (
    <div className="flex flex-col items-center gap-2">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        role="img"
        aria-label={value === null ? `${label}: not analysed yet` : `${label}: ${Math.round(v)} percent, ${band.label}`}
      >
        <circle cx={size / 2} cy={size / 2} r={r} className="fill-none stroke-secondary" strokeWidth={12} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          className={cn("fill-none transition-all duration-700", TONE[band.tone])}
          strokeWidth={12}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c - (v / 100) * c}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
        <text x="50%" y="50%" dominantBaseline="central" textAnchor="middle" className="fill-foreground text-3xl font-bold">
          {value === null ? "—" : `${Math.round(v)}%`}
        </text>
      </svg>
      <span className="text-sm text-muted-foreground">{value === null ? "Run a gap analysis" : band.label}</span>
    </div>
  );
}
