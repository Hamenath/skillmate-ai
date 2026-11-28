import { useQueryClient } from "@tanstack/react-query";
import { Bot, Clock, Loader2, Send, User as UserIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { errorMessage } from "@/api/client";
import { qk, useAnswer, useInterview, useInterviewReport, useInterviews, useProfile, useRoles, useStartInterview } from "@/api/hooks";
import type { InterviewTurn } from "@/api/types";
import { JobProgress } from "@/components/JobProgress";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/States";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { useJobStatus } from "@/lib/useJobStatus";
import { answerSchema, firstError } from "@/lib/validation";
import { formatDate } from "@/lib/utils";

function useTimer(key: string | number | null) {
  const [secs, setSecs] = useState(0);
  useEffect(() => {
    setSecs(0);
    if (key === null) return;
    const t = setInterval(() => setSecs((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [key]);
  return `${String(Math.floor(secs / 60)).padStart(2, "0")}:${String(secs % 60).padStart(2, "0")}`;
}

function ScoreCard({ turn }: { turn: InterviewTurn }) {
  if (!turn.score) return null;
  return (
    <div className="ml-10 rounded-md border bg-muted/50 p-3 text-sm" data-testid="score-card">
      <div className="mb-2 flex flex-wrap gap-2">
        {(["correctness", "depth", "clarity"] as const).map((d) => (
          <Badge key={d} variant="outline" className="capitalize">{d}: {turn.score![d]}/10</Badge>
        ))}
        <Badge>Avg {turn.score.average.toFixed(1)}</Badge>
      </div>
      <p>{turn.feedback}</p>
    </div>
  );
}

function Report({ id }: { id: string }) {
  const report = useInterviewReport(id, true);
  if (report.isLoading) return <LoadingState label="Loading report" />;
  if (report.error) return <ErrorState error={report.error} onRetry={() => report.refetch()} />;
  const r = report.data!;
  return (
    <Card data-testid="interview-report">
      <CardHeader><CardTitle>Interview report</CardTitle><CardDescription>{r.summary}</CardDescription></CardHeader>
      <CardContent className="space-y-5">
        <p className="text-4xl font-bold">{Math.round(r.overall)}<span className="text-base font-normal text-muted-foreground">/100</span></p>
        <div className="grid gap-3 sm:grid-cols-3">
          {Object.entries(r.dimensions).map(([k, v]) => (
            <div key={k} className="space-y-1">
              <div className="flex justify-between text-sm capitalize"><span>{k}</span><span>{v}/10</span></div>
              <Progress value={v * 10} aria-label={`${k} ${v} out of 10`} />
            </div>
          ))}
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <section><h3 className="mb-1 font-semibold">Strengths</h3><ul className="list-inside list-disc text-sm">{r.strengths.map((s) => <li key={s}>{s}</li>)}</ul></section>
          <section><h3 className="mb-1 font-semibold">Work on</h3><ul className="list-inside list-disc text-sm">{r.weaknesses.map((s) => <li key={s}>{s}</li>)}</ul></section>
        </div>
        <section>
          <h3 className="mb-2 font-semibold">Your 3-step study plan</h3>
          <ol className="space-y-2">
            {r.study_plan.map((s, i) => (
              <li key={i} className="rounded-md border p-3 text-sm"><p className="font-medium">{i + 1}. {s.topic}</p><p className="text-muted-foreground">{s.why}</p><p>{s.action}</p></li>
            ))}
          </ol>
        </section>
      </CardContent>
    </Card>
  );
}

export default function InterviewPage() {
  const qc = useQueryClient();
  const profile = useProfile();
  const roles = useRoles();
  const history = useInterviews();
  const start = useStartInterview();
  const answer = useAnswer();
  const [role, setRole] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const iv = useInterview(activeId);
  const current = iv.data?.current_question ?? null;
  const timer = useTimer(current ? `${activeId}-${current.idx}` : null);
  const poll = useJobStatus(jobId, {
    onDone: () => {
      setJobId(null);
      void qc.invalidateQueries({ queryKey: qk.interview(activeId ?? "") });
      void qc.invalidateQueries({ queryKey: qk.interviews });
      void qc.invalidateQueries({ queryKey: qk.progress });
    },
  });

  useEffect(() => {
    if (!role && profile.data?.target_role_slug) setRole(profile.data.target_role_slug);
  }, [profile.data, role]);

  const begin = async () => {
    setError(null);
    try {
      const res = await start.mutateAsync(role);
      qc.setQueryData(qk.interview(res.id), res);
      setActiveId(res.id);
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const submit = async () => {
    const err = firstError(answerSchema.safeParse({ answer: text }));
    setError(err);
    if (err || !activeId) return;
    try {
      const res = await answer.mutateAsync({ id: activeId, answer: text.trim() });
      setText("");
      setJobId(res.job_id);
      void qc.invalidateQueries({ queryKey: qk.interview(activeId) });
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const answered = iv.data?.turns.filter((t) => t.score).length ?? 0;
  return (
    <>
      <PageHeader title="Mock interview" description="Answer in your own words. Each answer is scored on correctness, depth and clarity." />
      {!activeId && (
        <Card className="mb-6">
          <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-end">
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="iv-role">Role</Label>
              <select id="iv-role" value={role} onChange={(e) => setRole(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
                <option value="" disabled>Select a role</option>
                {roles.data?.map((r) => <option key={r.slug} value={r.slug}>{r.title}</option>)}
              </select>
            </div>
            <Button onClick={begin} disabled={!role || start.isPending}>{start.isPending && <Loader2 className="animate-spin" />}Start interview</Button>
          </CardContent>
        </Card>
      )}
      {error && <Alert variant="destructive" className="mb-4">{error}</Alert>}

      {activeId && (iv.isLoading ? <LoadingState /> : iv.error ? <ErrorState error={iv.error} onRetry={() => iv.refetch()} /> : iv.data && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-muted-foreground">Question {Math.min(answered + 1, iv.data.total_questions)} of {iv.data.total_questions}</p>
            <div className="flex gap-2">
              {current && <Badge variant="outline"><Clock className="h-3 w-3" aria-hidden /><span aria-label="Time on this question">{timer}</span></Badge>}
              <Button variant="outline" size="sm" onClick={() => { setActiveId(null); setJobId(null); }}>Exit</Button>
            </div>
          </div>
          <Progress value={(answered / iv.data.total_questions) * 100} aria-label="Interview progress" />
          <ol className="space-y-4" aria-label="Conversation" aria-live="polite">
            {iv.data.turns.map((t) => (
              <li key={t.idx} className="space-y-2">
                <div className="flex gap-2">
                  <Bot className="mt-1 h-6 w-6 shrink-0 text-primary" aria-hidden />
                  <div className="rounded-lg bg-accent p-3 text-sm text-accent-foreground">
                    {t.kind === "followup" && <span className="mb-1 block text-xs font-semibold uppercase">Follow-up</span>}
                    <span data-testid="question">{t.question}</span>
                  </div>
                </div>
                {t.answer && (
                  <div className="flex justify-end gap-2">
                    <div className="max-w-[85%] whitespace-pre-wrap rounded-lg border p-3 text-sm">{t.answer}</div>
                    <UserIcon className="mt-1 h-6 w-6 shrink-0 text-muted-foreground" aria-hidden />
                  </div>
                )}
                <ScoreCard turn={t} />
              </li>
            ))}
          </ol>
          {jobId && <JobProgress poll={poll} label="Scoring your answer" />}
          {iv.data.status === "active" && current && !jobId && (
            <Card>
              <CardContent className="space-y-3 p-4">
                <Label htmlFor="answer">Your answer</Label>
                <Textarea
                  id="answer"
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  maxLength={5000}
                  placeholder="Explain the concept, give an example from a project, mention trade-offs…"
                  onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) void submit(); }}
                />
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-muted-foreground">{text.length}/5000 · Ctrl+Enter to send</span>
                  <Button onClick={submit} disabled={answer.isPending}>{answer.isPending ? <Loader2 className="animate-spin" /> : <Send />}Submit answer</Button>
                </div>
              </CardContent>
            </Card>
          )}
          {iv.data.status === "completed" && <Report id={iv.data.id} />}
        </div>
      ))}

      {!activeId && (
        <section aria-labelledby="past" className="mt-6">
          <h2 id="past" className="mb-3 text-lg font-semibold">Past interviews</h2>
          {history.isLoading ? <LoadingState rows={2} /> : history.error ? <ErrorState error={history.error} onRetry={() => history.refetch()} /> : !history.data?.items.length ? (
            <EmptyState title="No interviews yet" description="Start one above — it takes about 10 minutes." />
          ) : (
            <ul className="space-y-2">
              {history.data.items.map((h) => (
                <li key={h.id}>
                  <button onClick={() => setActiveId(h.id)} className="flex w-full items-center justify-between rounded-md border p-3 text-left text-sm hover:bg-accent">
                    <span>{formatDate(h.created_at)} · {h.turns.length} questions</span>
                    <Badge variant={h.status === "completed" ? "success" : "outline"}>{h.status === "completed" ? `${Math.round(h.overall ?? 0)}/100` : h.status}</Badge>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </>
  );
}
