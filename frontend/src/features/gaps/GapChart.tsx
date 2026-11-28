import { Bar, BarChart, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { chartKind, toRadarData } from "@/lib/gap";

export function GapChart({ byCategory }: { byCategory: Record<string, number> }) {
  const data = toRadarData(byCategory);
  const kind = chartKind(data);
  if (kind === "empty") return <p className="text-sm text-muted-foreground">No category data.</p>;
  const summary = data.map((d) => `${d.label} ${d.value}%`).join(", ");
  return (
    <figure>
      <div className="h-72" role="img" aria-label={`Readiness by category: ${summary}`}>
        <ResponsiveContainer width="100%" height="100%">
          {kind === "radar" ? (
            <RadarChart data={data} outerRadius="72%">
              <PolarGrid className="stroke-border" />
              <PolarAngleAxis dataKey="label" tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }} />
              <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
              <Radar dataKey="value" stroke="hsl(var(--primary))" fill="hsl(var(--primary))" fillOpacity={0.35} />
              <Tooltip formatter={(v: number) => `${v}%`} />
            </RadarChart>
          ) : (
            <BarChart data={data} layout="vertical" margin={{ left: 20 }}>
              <XAxis type="number" domain={[0, 100]} />
              <YAxis type="category" dataKey="label" width={110} />
              <Bar dataKey="value" fill="hsl(var(--primary))" />
              <Tooltip formatter={(v: number) => `${v}%`} />
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">{summary}</figcaption>
    </figure>
  );
}
