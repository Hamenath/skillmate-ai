import { ArrowRight, Flame, ListChecks, MessagesSquare } from "lucide-react";
import { Link } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useProgress, useResumes, useToggleItem } from "@/api/hooks";
import { ReadinessRing } from "@/components/ReadinessRing";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/States";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Progress } from "@/components/ui/progress";
import { useAuthStore } from "@/store/auth";

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const progress = useProgress();
  const resumes = useResumes();
  const toggle = useToggleItem();

  if (progress.isLoading || resumes.isLoading) return <LoadingState label="Loading dashboard" rows={4} />;
  if (progress.error) return <ErrorState error={progress.error} onRetry={() => progress.refetch()} />;
  const p = progress.data!;
  const hasResume = (resumes.data?.total ?? 0) > 0;
  const trend = p.readiness_trend.map((t) => ({ date: new Date(t.date).toLocaleDateString(undefined, { month: "short", day: "numeric" }), readiness: t.readiness }));

  return (
    <>
      <PageHeader title={`Hi ${user?.name?.split(" ")[0] ?? "there"} 👋`} description="Here is where you stand today." />
      {!hasResume && (
        <div className="mb-6">
          <EmptyState
            title="Start by uploading your resume"
            description="We will score it, extract your skills and compare them against your target role."
            action={<Button asChild><Link to="/resume">Upload resume <ArrowRight /></Link></Button>}
          />
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-base">Readiness</CardTitle></CardHeader>
          <CardContent className="flex flex-col items-center">
            <ReadinessRing value={p.readiness} size={130} />
            {p.readiness_change !== 0 && (
              <p className="mt-1 text-xs text-muted-foreground">{p.readiness_change > 0 ? "+" : ""}{p.readiness_change} pts since first analysis</p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-base">Streak</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            <p className="flex items-center gap-2 text-4xl font-bold"><Flame className="h-8 w-8 text-warning" aria-hidden />{p.streak.current}<span className="text-base font-normal text-muted-foreground">{p.streak.current === 1 ? "day" : "days"}</span></p>
            <p className="text-sm text-muted-foreground">Longest: {p.streak.longest} {p.streak.longest === 1 ? "day" : "days"} · {p.streak.active_today ? "Active today ✓" : "Complete a topic to keep it going"}</p>
            <p className="text-sm text-muted-foreground">{Math.round(p.total_minutes / 60)} h learned in total</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-base">Roadmap</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <p className="text-4xl font-bold">{Math.round(p.completion.percent)}%</p>
            <Progress value={p.completion.percent} aria-label="Roadmap completion" />
            <p className="text-sm text-muted-foreground">{p.completion.done} of {p.completion.total} items done</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-base">Last interview</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {p.last_interview?.overall != null ? (
              <>
                <p className="text-4xl font-bold">{Math.round(p.last_interview.overall)}<span className="text-base font-normal text-muted-foreground">/100</span></p>
                <Button asChild variant="outline" size="sm"><Link to="/interview">Practice again</Link></Button>
              </>
            ) : (
              <>
                <p className="text-sm text-muted-foreground">No interviews yet.</p>
                <Button asChild variant="outline" size="sm"><Link to="/interview"><MessagesSquare /> Start a mock interview</Link></Button>
              </>
            )}
          </CardContent>
        </Card>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><ListChecks className="h-5 w-5" aria-hidden /> Next roadmap tasks</CardTitle>
            <CardDescription>Tick them off as you go — it updates your streak.</CardDescription>
          </CardHeader>
          <CardContent>
            {p.next_items.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                {p.roadmap_id ? "All done — great work! " : "No roadmap yet. "}
                <Link to="/roadmap" className="text-primary underline-offset-4 hover:underline">{p.roadmap_id ? "View roadmap" : "Generate one"}</Link>
              </p>
            ) : (
              <ul className="space-y-3">
                {p.next_items.map((it) => (
                  <li key={it.id} className="flex items-start gap-3">
                    <Checkbox
                      id={`next-${it.id}`}
                      onCheckedChange={() => toggle.mutate({ id: it.id, completed: true }, { onSettled: () => progress.refetch() })}
                      aria-label={`Mark "${it.topic}" as done`}
                    />
                    <label htmlFor={`next-${it.id}`} className="text-sm">
                      <span className="font-medium">Week {it.week}:</span> {it.topic}
                    </label>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Readiness over time</CardTitle>
            <CardDescription>Each gap analysis adds a point.</CardDescription>
          </CardHeader>
          <CardContent>
            {trend.length < 2 ? (
              <p className="text-sm text-muted-foreground">Run at least two analyses to see your trend. <Link to="/gaps" className="text-primary underline-offset-4 hover:underline">Analyse now</Link></p>
            ) : (
              <div className="h-56" role="img" aria-label={`Readiness trend from ${trend[0].readiness}% to ${trend[trend.length - 1].readiness}%`}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trend} margin={{ left: -20, right: 8, top: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
                    <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="readiness" stroke="hsl(var(--primary))" strokeWidth={2} dot />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
