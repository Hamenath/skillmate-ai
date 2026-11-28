import { useQueryClient } from "@tanstack/react-query";
import { Loader2, Map } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, errorMessage } from "@/api/client";
import { qk, useAnalyzeGaps, useLatestGap, useProfile, useRoles } from "@/api/hooks";
import type { GapSkill } from "@/api/types";
import { JobProgress } from "@/components/JobProgress";
import { ReadinessRing } from "@/components/ReadinessRing";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/States";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { gapCounts, levelLabel } from "@/lib/gap";
import { formatDate } from "@/lib/utils";
import { useJobStatus } from "@/lib/useJobStatus";
import { GapChart } from "./GapChart";

function Chips({ skills, variant, empty }: { skills: GapSkill[]; variant: "success" | "warning" | "destructive"; empty: string }) {
  if (!skills.length) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return (
    <ul className="flex flex-wrap gap-2">
      {skills.map((s) => (
        <li key={s.slug}>
          <Badge variant={variant} title={`Weight ${s.weight.toFixed(1)} · ${levelLabel(s.level)}`}>
            {s.name} <span className="opacity-80">· {Math.round(s.coverage * 100)}%</span>
          </Badge>
        </li>
      ))}
    </ul>
  );
}

export default function GapPage() {
  const qc = useQueryClient();
  const profile = useProfile();
  const roles = useRoles();
  const gap = useLatestGap();
  const analyze = useAnalyzeGaps();
  const [role, setRole] = useState("");
  const [jobId, setJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const poll = useJobStatus(jobId, {
    onDone: () => {
      void qc.invalidateQueries({ queryKey: qk.gapLatest });
      void qc.invalidateQueries({ queryKey: qk.progress });
    },
  });

  useEffect(() => {
    if (!role && profile.data?.target_role_slug) setRole(profile.data.target_role_slug);
  }, [profile.data, role]);

  const run = async () => {
    setError(null);
    try {
      const res = await analyze.mutateAsync(role);
      setJobId(res.job_id);
    } catch (e) {
      setError(e instanceof ApiError && e.code === "no_resume" ? "Upload a resume first, then run the analysis." : errorMessage(e));
    }
  };

  const g = gap.data;
  return (
    <>
      <PageHeader title="Skill gap analysis" description="How your skills compare with what the role needs." />
      <Card className="mb-6">
        <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-1.5">
            <Label htmlFor="gap-role">Target role</Label>
            <select id="gap-role" value={role} onChange={(e) => setRole(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="" disabled>Select a role</option>
              {roles.data?.map((r) => <option key={r.slug} value={r.slug}>{r.title}</option>)}
            </select>
          </div>
          <Button onClick={run} disabled={!role || analyze.isPending || poll.state === "polling"}>
            {(analyze.isPending || poll.state === "polling") && <Loader2 className="animate-spin" />} Analyse
          </Button>
        </CardContent>
      </Card>
      {error && <Alert variant="destructive" className="mb-4">{error} {error.startsWith("Upload") && <Link to="/resume" className="underline">Go to resume</Link>}</Alert>}
      {jobId && poll.state !== "done" && <div className="mb-6"><JobProgress poll={poll} label="Analysing skills" onRetry={poll.state === "failed" ? run : undefined} /></div>}

      {gap.isLoading ? (
        <LoadingState />
      ) : gap.error ? (
        <ErrorState error={gap.error} onRetry={() => gap.refetch()} />
      ) : !g ? (
        <EmptyState title="No analysis yet" description="Pick a role and press Analyse. You need an uploaded resume first." />
      ) : (
        <div className="space-y-6" data-testid="gap-result">
          <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-base">{g.role_title}</CardTitle><CardDescription>{formatDate(g.created_at)}</CardDescription></CardHeader>
              <CardContent className="flex flex-col items-center gap-3">
                <ReadinessRing value={g.readiness} />
                <dl className="grid w-full grid-cols-3 text-center text-sm">
                  {(["matched", "weak", "missing"] as const).map((k) => (
                    <div key={k}><dt className="text-muted-foreground capitalize">{k}</dt><dd className="text-xl font-bold">{gapCounts(g)[k]}</dd></div>
                  ))}
                </dl>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-0"><CardTitle className="text-base">Readiness by category</CardTitle></CardHeader>
              <CardContent><GapChart byCategory={g.by_category} /></CardContent>
            </Card>
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">Missing skills</CardTitle><CardDescription>Required by the role but not found in your resume.</CardDescription></CardHeader>
            <CardContent><Chips skills={g.missing} variant="destructive" empty="Nothing missing — impressive!" /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">Weak skills</CardTitle><CardDescription>Listed, but with little evidence of use.</CardDescription></CardHeader>
            <CardContent><Chips skills={g.weak} variant="warning" empty="No weak skills." /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">Matched skills</CardTitle></CardHeader>
            <CardContent><Chips skills={g.matched} variant="success" empty="No matched skills yet." /></CardContent>
          </Card>
          <div className="flex justify-end"><Button asChild><Link to="/roadmap"><Map /> Build my roadmap</Link></Button></div>
        </div>
      )}
    </>
  );
}
