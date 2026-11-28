import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ExternalLink, FileUp, Trash2, TriangleAlert } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage, uploadWithProgress } from "@/api/client";
import { qk, useResume, useResumes } from "@/api/hooks";
import type { JobAccepted, ResumeDetail } from "@/api/types";
import { JobProgress } from "@/components/JobProgress";
import { ReadinessRing } from "@/components/ReadinessRing";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/States";
import { toast } from "@/lib/toast";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { formatDate } from "@/lib/utils";
import { useJobStatus } from "@/lib/useJobStatus";
import { firstError, resumeFileSchema } from "@/lib/validation";

const PRIORITY = { high: "destructive", medium: "warning", low: "secondary" } as const;

export default function ResumePage() {
  const qc = useQueryClient();
  const resumes = useResumes();
  const [selected, setSelected] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [uploadPct, setUploadPct] = useState<number | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const latestId = selected ?? resumes.data?.items[0]?.id ?? null;
  const detail = useResume(latestId);

  const poll = useJobStatus(jobId, {
    onDone: (j) => {
      void qc.invalidateQueries({ queryKey: qk.resumes });
      void qc.invalidateQueries({ queryKey: qk.profile });
      if (j.resource_id) {
        void qc.invalidateQueries({ queryKey: qk.resume(j.resource_id) });
        setSelected(j.resource_id);
      }
      toast.success("Resume analysed");
    },
  });

  useEffect(() => {
    if (poll.state === "failed") void qc.invalidateQueries({ queryKey: qk.resumes });
  }, [poll.state, qc]);

  const onFile = async (file: File | undefined) => {
    setFileError(null);
    if (!file) return;
    const err = firstError(resumeFileSchema.safeParse(file));
    if (err) return setFileError(err);
    const fd = new FormData();
    fd.append("file", file);
    try {
      setUploadPct(0);
      const res = await uploadWithProgress<JobAccepted>("/resumes", fd, setUploadPct);
      setJobId(res.job_id);
    } catch (e) {
      setFileError(errorMessage(e));
    } finally {
      setUploadPct(null);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const remove = async (id: string) => {
    try {
      await api(`/resumes/${id}`, { method: "DELETE" });
      setSelected(null);
      await qc.invalidateQueries({ queryKey: qk.resumes });
      toast.success("Resume deleted");
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  return (
    <>
      <PageHeader title="Resume" description="Upload a PDF (max 5 MB). We extract your skills and score it." />
      <Card className="mb-6">
        <CardContent className="space-y-3 p-5">
          <Label htmlFor="resume-file" className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed p-8 text-center hover:bg-accent">
            <FileUp className="h-8 w-8 text-primary" aria-hidden />
            <span className="font-semibold">Choose a PDF resume</span>
            <span className="text-sm font-normal text-muted-foreground">Text-based PDFs work best. Scanned images are not supported yet.</span>
          </Label>
          <input
            ref={inputRef}
            id="resume-file"
            data-testid="resume-input"
            type="file"
            accept="application/pdf,.pdf"
            className="sr-only"
            aria-describedby={fileError ? "resume-error" : undefined}
            onChange={(e) => onFile(e.target.files?.[0])}
          />
          {uploadPct !== null && (
            <div className="space-y-1">
              <Progress value={uploadPct} aria-label="Upload progress" />
              <p className="text-xs text-muted-foreground">Uploading… {uploadPct}%</p>
            </div>
          )}
          {fileError && <Alert id="resume-error" variant="destructive">{fileError}</Alert>}
        </CardContent>
      </Card>
      {jobId && poll.state !== "done" && (
        <div className="mb-6">
          <JobProgress poll={poll} label="Analysing resume" onRetry={poll.state === "failed" ? () => inputRef.current?.click() : undefined} />
        </div>
      )}

      {resumes.isLoading ? (
        <LoadingState />
      ) : resumes.error ? (
        <ErrorState error={resumes.error} onRetry={() => resumes.refetch()} />
      ) : !resumes.data?.items.length ? (
        <EmptyState title="No resume yet" description="Upload your resume above to get your score and skill profile." />
      ) : (
        <div className="grid gap-6 xl:grid-cols-[1fr_280px]">
          <div className="min-w-0">
            {detail.isLoading ? <LoadingState /> : detail.error ? <ErrorState error={detail.error} onRetry={() => detail.refetch()} /> : detail.data && <ResumeView r={detail.data} />}
          </div>
          <Card className="h-fit">
            <CardHeader><CardTitle className="text-base">History</CardTitle></CardHeader>
            <CardContent>
              <ul className="space-y-2">
                {resumes.data.items.map((r) => (
                  <li key={r.id} className="flex items-center justify-between gap-2 rounded-md border p-2">
                    <button className="min-w-0 text-left" onClick={() => setSelected(r.id)} aria-current={r.id === latestId}>
                      <span className="block truncate text-sm font-medium">{r.original_filename}</span>
                      <span className="text-xs text-muted-foreground">{formatDate(r.created_at)} · {r.status === "done" ? `${r.score}/100` : r.status}</span>
                    </button>
                    <Button variant="ghost" size="icon" aria-label={`Delete ${r.original_filename}`} onClick={() => remove(r.id)}>
                      <Trash2 />
                    </Button>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </div>
      )}
    </>
  );
}

function ResumeView({ r }: { r: ResumeDetail }) {
  if (r.status === "failed") return <Alert variant="destructive"><TriangleAlert className="h-4 w-4" />Parsing failed: {r.error}</Alert>;
  if (r.status !== "done" || !r.feedback_json || !r.parsed_json) return <LoadingState label="Processing resume" />;
  const fb = r.feedback_json;
  const p = r.parsed_json;
  return (
    <div className="space-y-6" data-testid="resume-result">
      <Card>
        <CardContent className="grid gap-6 p-5 md:grid-cols-[auto_1fr]">
          <ReadinessRing value={r.score} label="Resume score" />
          <div className="space-y-3">
            <h2 className="text-lg font-semibold">Score breakdown</h2>
            {Object.entries(fb.rubric).map(([k, v]) => (
              <div key={k} className="space-y-1">
                <div className="flex justify-between text-sm"><span>{v.label}</span><span className="font-medium">{v.score}/{v.max}</span></div>
                <Progress value={(v.score / v.max) * 100} aria-label={`${v.label}: ${v.score} of ${v.max}`} />
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Top fixes</CardTitle><CardDescription>{fb.summary}</CardDescription></CardHeader>
        <CardContent>
          <ul className="space-y-3">
            {fb.fixes.map((f, i) => (
              <li key={i} className="rounded-md border p-3">
                <div className="mb-1 flex flex-wrap items-center gap-2"><Badge variant={PRIORITY[f.priority]}>{f.priority}</Badge><span className="font-medium">{f.area}</span></div>
                <p className="text-sm text-muted-foreground">{f.issue}</p>
                <p className="mt-1 text-sm">{f.suggestion}</p>
              </li>
            ))}
          </ul>
          {fb.strengths.length > 0 && (
            <ul className="mt-4 space-y-1">
              {fb.strengths.map((s) => <li key={s} className="flex items-center gap-2 text-sm"><CheckCircle2 className="h-4 w-4 text-success" aria-hidden />{s}</li>)}
            </ul>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Skills we found</CardTitle><CardDescription>Level from 1 (listed) to 3 (used with results). Amber skills are not in our taxonomy yet and are flagged for review.</CardDescription></CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {fb.skills.map((s) => (
            <Badge key={s.raw} variant={s.needs_review ? "warning" : "secondary"} title={s.needs_review ? "Unrecognised skill — flagged for review" : `Matched by ${s.method}`}>
              {s.name} · L{s.level}
            </Badge>
          ))}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Parsed resume</CardTitle><CardDescription>{p.name} · {p.email}</CardDescription></CardHeader>
        <CardContent className="space-y-4 text-sm">
          {p.education.length > 0 && <section><h3 className="mb-1 font-semibold">Education</h3><ul className="list-inside list-disc">{p.education.map((e, i) => <li key={i}>{[e.degree, e.field, e.institution, e.year].filter(Boolean).join(" · ")}</li>)}</ul></section>}
          {p.experience.length > 0 && <section><h3 className="mb-1 font-semibold">Experience</h3>{p.experience.map((e, i) => <div key={i} className="mb-2"><p className="font-medium">{e.title}{e.company && ` — ${e.company}`}</p><ul className="list-inside list-disc text-muted-foreground">{e.bullets.map((b, j) => <li key={j}>{b}</li>)}</ul></div>)}</section>}
          {p.projects.length > 0 && <section><h3 className="mb-1 font-semibold">Projects</h3>{p.projects.map((pr, i) => <p key={i}><span className="font-medium">{pr.name}</span>{pr.technologies.length > 0 && <span className="text-muted-foreground"> ({pr.technologies.join(", ")})</span>}</p>)}</section>}
          {p.links.length > 0 && <section><h3 className="mb-1 font-semibold">Links</h3>{p.links.map((l) => <a key={l} href={l.startsWith("http") ? l : `https://${l}`} target="_blank" rel="noopener noreferrer" className="mr-3 inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline">{l}<ExternalLink className="h-3 w-3" aria-hidden /></a>)}</section>}
        </CardContent>
      </Card>
      <div className="flex justify-end"><Button asChild><Link to="/gaps">Analyse skill gaps →</Link></Button></div>
    </div>
  );
}
