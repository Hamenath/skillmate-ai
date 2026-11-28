import { describe, expect, it } from "vitest";
import { categoryLabel, chartKind, gapCounts, levelLabel, readinessBand, toRadarData, topGaps } from "@/lib/gap";
import type { GapSkill } from "@/api/types";

const skill = (slug: string, weight: number, coverage: number, category = "web"): GapSkill => ({
  slug, name: slug, category, weight, level: Math.round(coverage * 3), coverage,
});

describe("toRadarData", () => {
  it("maps categories to labelled, clamped, rounded points sorted by label", () => {
    const data = toRadarData({ web: 66.67, ml: 120, data: -5, "soft-skills": Number.NaN });
    expect(data.map((d) => d.label)).toEqual(["Data", "Machine learning", "Soft skills", "Web"]);
    expect(data.find((d) => d.category === "ml")?.value).toBe(100);
    expect(data.find((d) => d.category === "data")?.value).toBe(0);
    expect(data.find((d) => d.category === "soft-skills")?.value).toBe(0);
    expect(data.find((d) => d.category === "web")?.value).toBe(67);
    expect(data.every((d) => d.fullMark === 100)).toBe(true);
  });

  it("returns an empty list for no categories", () => {
    expect(toRadarData({})).toEqual([]);
  });
});

describe("chartKind", () => {
  it("uses a radar only with 3+ axes", () => {
    expect(chartKind([])).toBe("empty");
    expect(chartKind(toRadarData({ a: 1, b: 2 }))).toBe("bar");
    expect(chartKind(toRadarData({ a: 1, b: 2, c: 3 }))).toBe("radar");
  });
});

describe("labels and bands", () => {
  it("labels known and unknown categories", () => {
    expect(categoryLabel("cs-fundamentals")).toBe("CS fundamentals");
    expect(categoryLabel("quantum-stuff")).toBe("Quantum stuff");
  });
  it("bands readiness", () => {
    expect(readinessBand(10).tone).toBe("destructive");
    expect(readinessBand(40).tone).toBe("warning");
    expect(readinessBand(69.9).tone).toBe("warning");
    expect(readinessBand(70).label).toBe("Interview ready");
  });
  it("labels levels and clamps", () => {
    expect(levelLabel(0)).toBe("Not yet");
    expect(levelLabel(3)).toBe("Strong");
    expect(levelLabel(9)).toBe("Strong");
    expect(levelLabel(-1)).toBe("Not yet");
  });
});

describe("topGaps / gapCounts", () => {
  const gap = { matched: [skill("git", 5, 1)], weak: [skill("css", 20, 0.33)], missing: [skill("react", 10, 0), skill("ts", 15, 0)] };
  it("prioritises missing skills, then weight", () => {
    expect(topGaps(gap).map((s) => s.slug)).toEqual(["ts", "react", "css"]);
    expect(topGaps(gap, 1).map((s) => s.slug)).toEqual(["ts"]);
  });
  it("counts buckets", () => {
    expect(gapCounts(gap)).toEqual({ total: 4, matched: 1, weak: 1, missing: 2 });
  });
});
