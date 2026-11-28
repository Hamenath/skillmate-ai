import type { GapSkill, GapSnapshot } from "@/api/types";

export const CATEGORY_LABELS: Record<string, string> = {
  languages: "Languages",
  ml: "Machine learning",
  data: "Data",
  web: "Web",
  mobile: "Mobile",
  cloud: "Cloud",
  devops: "DevOps",
  databases: "Databases",
  tools: "Tools",
  testing: "Testing",
  security: "Security",
  "cs-fundamentals": "CS fundamentals",
  business: "Business",
  "soft-skills": "Soft skills",
  custom: "Other",
};

export function categoryLabel(cat: string): string {
  return CATEGORY_LABELS[cat] ?? cat.replace(/-/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

export interface RadarPoint { category: string; label: string; value: number; fullMark: 100 }

/** Radar chart data: one axis per category, values clamped to 0-100, sorted by label for a stable shape. */
export function toRadarData(byCategory: Record<string, number>): RadarPoint[] {
  return Object.entries(byCategory)
    .map(([category, v]) => ({
      category,
      label: categoryLabel(category),
      value: Math.round(Math.max(0, Math.min(100, Number.isFinite(v) ? v : 0))),
      fullMark: 100 as const,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/** A radar needs at least three axes to be readable; with fewer we show bars instead. */
export function chartKind(points: RadarPoint[]): "radar" | "bar" | "empty" {
  if (points.length === 0) return "empty";
  return points.length >= 3 ? "radar" : "bar";
}

export type Band = { label: string; tone: "destructive" | "warning" | "success" };

export function readinessBand(readiness: number): Band {
  if (readiness >= 70) return { label: "Interview ready", tone: "success" };
  if (readiness >= 40) return { label: "Getting there", tone: "warning" };
  return { label: "Early stage", tone: "destructive" };
}

export function levelLabel(level: number): string {
  return ["Not yet", "Beginner", "Working", "Strong"][Math.max(0, Math.min(3, level))] ?? "Not yet";
}

/** Top gaps to focus on: missing first, then weak, by weight. */
export function topGaps(gap: Pick<GapSnapshot, "missing" | "weak">, n = 5): GapSkill[] {
  return [...gap.missing, ...gap.weak].sort((a, b) => (a.coverage === 0 ? -1 : 0) - (b.coverage === 0 ? -1 : 0) || b.weight - a.weight).slice(0, n);
}

export function gapCounts(gap: Pick<GapSnapshot, "matched" | "weak" | "missing">) {
  const total = gap.matched.length + gap.weak.length + gap.missing.length;
  return { total, matched: gap.matched.length, weak: gap.weak.length, missing: gap.missing.length };
}
