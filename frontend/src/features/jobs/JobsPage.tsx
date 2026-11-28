import { Briefcase, MapPin } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useJobMatches } from "@/api/hooks";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/States";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";

const CITIES = ["", "Chennai", "Bangalore", "Hyderabad", "Pune", "Remote"];
const name = (slug: string) => slug.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

export default function JobsPage() {
  const [city, setCity] = useState("");
  const jobs = useJobMatches(city);
  return (
    <>
      <PageHeader title="Job matches" description="Ranked by how closely your resume matches each job, with a boost for your cities and experience level." />
      <Alert variant="info" className="mb-4">These listings are <strong>sample data</strong> for demonstration. Import real listings with the CSV/JSON importer.</Alert>
      <div className="mb-4 max-w-xs space-y-1.5">
        <Label htmlFor="city">City</Label>
        <select id="city" value={city} onChange={(e) => setCity(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
          {CITIES.map((c) => <option key={c} value={c}>{c || "All cities"}</option>)}
        </select>
      </div>
      {jobs.isLoading ? (
        <LoadingState />
      ) : jobs.error ? (
        <ErrorState error={jobs.error} onRetry={() => jobs.refetch()} />
      ) : jobs.data === null ? (
        <EmptyState title="Upload a resume to see matches" action={<Button asChild><Link to="/resume">Upload resume</Link></Button>} />
      ) : !jobs.data?.items.length ? (
        <EmptyState title="No matches for this filter" description="Try another city." />
      ) : (
        <ul className="space-y-3" data-testid="job-list">
          {jobs.data.items.map((m, i) => (
            <li key={m.job.id}>
              <Card>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base"><span className="text-muted-foreground">#{i + 1}</span> {m.job.title}</CardTitle>
                      <p className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
                        <span className="inline-flex items-center gap-1"><Briefcase className="h-3 w-3" aria-hidden />{m.job.company}</span>
                        <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" aria-hidden />{m.job.location}</span>
                        <span className="capitalize">{m.job.experience_level}</span>
                      </p>
                    </div>
                    <div className="w-32 text-right">
                      <p className="text-2xl font-bold">{Math.round(m.fit_percent)}%</p>
                      <Progress value={m.fit_percent} aria-label={`Fit ${Math.round(m.fit_percent)} percent`} />
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-2 text-sm">
                  <div className="flex flex-wrap gap-1">
                    {m.city_match && <Badge variant="success">City match +10%</Badge>}
                    {m.experience_match && <Badge variant="success">Experience match +5%</Badge>}
                    {m.job.is_sample && <Badge variant="outline">Sample</Badge>}
                  </div>
                  {m.matched_skills.length > 0 && <p><span className="font-medium">You have:</span> {m.matched_skills.map(name).join(", ")}</p>}
                  {m.missing_skills.length > 0 && <p><span className="font-medium">To learn:</span> {m.missing_skills.map(name).join(", ")}</p>}
                  <details><summary className="cursor-pointer text-muted-foreground">Description</summary><p className="mt-1">{m.job.description}</p></details>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
