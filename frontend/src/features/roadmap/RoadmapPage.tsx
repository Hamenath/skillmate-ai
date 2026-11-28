import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Hammer, Loader2, Search } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { ApiError, errorMessage } from "@/api/client";
import { qk, useCreateRoadmap, useLatestRoadmap, useProfile, useToggleItem } from "@/api/hooks";
import type { RoadmapItem } from "@/api/types";
import { Field } from "@/components/Field";
import { JobProgress } from "@/components/JobProgress";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/States";
import { toast } from "@/lib/toast";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { useJobStatus } from "@/lib/useJobStatus";
import { roadmapSchema, type RoadmapInput, type RoadmapValues } from "@/lib/validation";

function ResourceLink({ item }: { item: RoadmapItem }) {
  if (item.resource_url)
    return (
      <a href={item.resource_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-sm text-primary underline-offset-4 hover:underline">
        {item.resource_title ?? "Resource"} <ExternalLink className="h-3 w-3" aria-hidden />
      </a>
    );
  if (item.resource_title?.startsWith("search: "))
    return (
      <span className="inline-flex items-center gap-1 text-sm text-muted-foreground">
        <Search className="h-3 w-3" aria-hidden /> {item.resource_title}
      </span>
    );
  return null;
}

function ItemRow({ item, onToggle }: { item: RoadmapItem; onToggle: (done: boolean) => void }) {
  const id = `item-${item.id}`;
  return (
    <li className="flex items-start gap-3 rounded-md border p-3">
      <Checkbox id={id} checked={item.completed} onCheckedChange={(v) => onToggle(v === true)} className="mt-0.5" />
      <div className="min-w-0 space-y-1">
        <label htmlFor={id} className={item.completed ? "text-muted-foreground line-through" : "font-medium"}>
          {item.mini_project ? <><Hammer className="mr-1 inline h-4 w-4 text-primary" aria-hidden />Mini-project: {item.mini_project}</> : item.topic}
        </label>
        {!item.mini_project && <div><ResourceLink item={item} /></div>}
        {item.resources && item.resources.length > 1 && (
          <details className="text-sm">
            <summary className="cursor-pointer text-muted-foreground">More free resources</summary>
            <ul className="mt-1 space-y-1">
              {item.resources.map((r) => (
                <li key={r.url}><a href={r.url} target="_blank" rel="noopener noreferrer" className="text-primary underline-offset-4 hover:underline">{r.title}</a></li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </li>
  );
}

export default function RoadmapPage() {
  const qc = useQueryClient();
  const profile = useProfile();
  const roadmap = useLatestRoadmap();
  const create = useCreateRoadmap();
  const toggle = useToggleItem();
  const [jobId, setJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<RoadmapInput, unknown, RoadmapValues>({ resolver: zodResolver(roadmapSchema), defaultValues: { weeks: 8, hours_per_week: 8 } });
  const poll = useJobStatus(jobId, {
    onDone: () => {
      void qc.invalidateQueries({ queryKey: qk.roadmap });
      void qc.invalidateQueries({ queryKey: qk.progress });
      void qc.invalidateQueries({ queryKey: qk.gapLatest });
      toast.success("Your roadmap is ready");
    },
  });

  const onSubmit = async (v: RoadmapValues) => {
    setError(null);
    const role = profile.data?.target_role_slug;
    if (!role) return setError("Set a target role in Settings first.");
    try {
      const res = await create.mutateAsync({ role_slug: role, ...v });
      setJobId(res.job_id);
    } catch (e) {
      setError(e instanceof ApiError && e.code === "no_resume" ? "Upload a resume first so we know your current skills." : errorMessage(e));
    }
  };

  const rm = roadmap.data;
  const busy = create.isPending || poll.state === "polling";
  return (
    <>
      <PageHeader title="Learning roadmap" description="A week-by-week plan that covers every missing skill." />
      <Card className="mb-6">
        <CardContent className="p-5">
          <form onSubmit={form.handleSubmit(onSubmit)} noValidate className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
            <Field label="Weeks" error={form.formState.errors.weeks?.message}>
              <Input type="number" inputMode="numeric" min={1} max={24} {...form.register("weeks")} />
            </Field>
            <Field label="Hours per week" error={form.formState.errors.hours_per_week?.message}>
              <Input type="number" inputMode="numeric" min={1} max={60} {...form.register("hours_per_week")} />
            </Field>
            <Button type="submit" disabled={busy}>{busy && <Loader2 className="animate-spin" />}{rm ? "Regenerate" : "Generate roadmap"}</Button>
          </form>
        </CardContent>
      </Card>
      {error && <Alert variant="destructive" className="mb-4">{error}</Alert>}
      {jobId && poll.state !== "done" && <div className="mb-6"><JobProgress poll={poll} label="Building your roadmap" onRetry={poll.state === "failed" ? form.handleSubmit(onSubmit) : undefined} /></div>}

      {roadmap.isLoading ? (
        <LoadingState />
      ) : roadmap.error ? (
        <ErrorState error={roadmap.error} onRetry={() => roadmap.refetch()} />
      ) : !rm ? (
        <EmptyState title="No roadmap yet" description="Choose how many weeks and hours you have, then generate your plan." />
      ) : rm.status === "failed" ? (
        <Alert variant="destructive">Roadmap generation failed: {rm.error}</Alert>
      ) : (
        <div className="space-y-4" data-testid="roadmap-result">
          <Card>
            <CardContent className="space-y-2 p-5">
              <div className="flex flex-wrap justify-between gap-2 text-sm">
                <span>{rm.weeks_per_plan} weeks · {rm.hours_per_week} h/week</span>
                <span className="font-medium">{rm.completion.done}/{rm.completion.total} done ({Math.round(rm.completion.percent)}%)</span>
              </div>
              <Progress value={rm.completion.percent} aria-label="Roadmap completion" />
            </CardContent>
          </Card>
          <Accordion type="multiple" defaultValue={["week-1"]} className="rounded-lg border bg-card px-4">
            {rm.weeks.map((w) => {
              const all = [...w.items, ...(w.mini_project ? [w.mini_project] : [])];
              const done = all.filter((i) => i.completed).length;
              return (
                <AccordionItem key={w.week} value={`week-${w.week}`}>
                  <AccordionTrigger>
                    <span className="flex flex-wrap items-center gap-2">
                      <span>Week {w.week}: {w.theme}</span>
                      {w.kind === "practice" && <Badge variant="secondary">Practice</Badge>}
                      <Badge variant={done === all.length ? "success" : "outline"}>{done}/{all.length}</Badge>
                    </span>
                  </AccordionTrigger>
                  <AccordionContent>
                    <ul className="space-y-2">
                      {all.map((it) => (
                        <ItemRow key={it.id} item={it} onToggle={(completed) => toggle.mutate({ id: it.id, completed }, { onError: (e) => toast.error(errorMessage(e)) })} />
                      ))}
                    </ul>
                  </AccordionContent>
                </AccordionItem>
              );
            })}
          </Accordion>
        </div>
      )}
    </>
  );
}
