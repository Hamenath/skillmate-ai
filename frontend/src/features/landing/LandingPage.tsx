import { ArrowRight, Briefcase, FileText, Map, MessagesSquare, Target, TrendingUp } from "lucide-react";
import { Link } from "react-router-dom";
import { Logo, ThemeToggle } from "@/app/AppShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useAuthStore } from "@/store/auth";

const FEATURES = [
  { icon: FileText, title: "Resume score", text: "Upload a PDF and get a 0–100 score with a transparent rubric and concrete fixes." },
  { icon: Target, title: "Skill gap analysis", text: "See matched, weak and missing skills for your target role and a readiness %." },
  { icon: Map, title: "Weekly roadmap", text: "A plan that fits your hours, with free resources and a mini-project each week." },
  { icon: TrendingUp, title: "Progress & streaks", text: "Tick off topics, keep a streak and watch your readiness climb." },
  { icon: MessagesSquare, title: "Mock interviews", text: "Role-specific questions, follow-ups and rubric scores on every answer." },
  { icon: Briefcase, title: "Job matches", text: "Jobs ranked by how well your resume fits, boosted for your cities." },
];

export default function LandingPage() {
  const authed = useAuthStore((s) => s.status === "authenticated");
  return (
    <div className="min-h-screen">
      <header className="container flex h-16 items-center justify-between">
        <Logo />
        <nav aria-label="Account" className="flex items-center gap-2">
          <ThemeToggle />
          {authed ? (
            <Button asChild>
              <Link to="/dashboard">Open dashboard</Link>
            </Button>
          ) : (
            <>
              <Button asChild variant="ghost">
                <Link to="/login">Log in</Link>
              </Button>
              <Button asChild>
                <Link to="/register">Sign up free</Link>
              </Button>
            </>
          )}
        </nav>
      </header>
      <main>
        <section className="container py-16 text-center sm:py-24">
          <p className="mb-3 text-sm font-semibold uppercase tracking-wide text-primary">AI career coach for students & freshers</p>
          <h1 className="mx-auto max-w-3xl text-4xl font-extrabold tracking-tight sm:text-5xl">
            Know exactly what to learn to land your first tech role
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-lg text-muted-foreground">
            Upload your resume, pick a target role like ML Engineer or Data Analyst, and get a readiness score, a week-by-week plan
            and interview practice — all in one place.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Button asChild size="lg">
              <Link to={authed ? "/dashboard" : "/register"}>
                Get started <ArrowRight />
              </Link>
            </Button>
            <Button asChild size="lg" variant="outline">
              <Link to="/login">I have an account</Link>
            </Button>
          </div>
        </section>
        <section aria-labelledby="features" className="container pb-20">
          <h2 id="features" className="sr-only">
            Features
          </h2>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <li key={f.title}>
                <Card className="h-full">
                  <CardContent className="space-y-2 p-5">
                    <f.icon className="h-6 w-6 text-primary" aria-hidden />
                    <h3 className="font-semibold">{f.title}</h3>
                    <p className="text-sm text-muted-foreground">{f.text}</p>
                  </CardContent>
                </Card>
              </li>
            ))}
          </ul>
        </section>
      </main>
      <footer className="border-t py-6 text-center text-sm text-muted-foreground">
        SkillMate AI · Your data is never used to train models · Job listings in this demo are sample data
      </footer>
    </div>
  );
}
