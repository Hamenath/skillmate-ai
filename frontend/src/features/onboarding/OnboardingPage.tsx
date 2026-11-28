import { Check, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { errorMessage } from "@/api/client";
import { useProfile, useRoles, useSaveProfile } from "@/api/hooks";
import { Logo, ThemeToggle } from "@/app/AppShell";
import { ErrorState, LoadingState } from "@/components/States";
import { Field } from "@/components/Field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { citiesSchema, educationSchema, firstError, roleStepSchema } from "@/lib/validation";
import { cn } from "@/lib/utils";

const CITIES = ["Chennai", "Bangalore", "Hyderabad", "Pune", "Remote"];
const LEVELS = [
  { value: "fresher", label: "Fresher / student" },
  { value: "junior", label: "Junior (1–3 yrs)" },
  { value: "mid", label: "Mid (3–5 yrs)" },
] as const;
const STEPS = ["Education", "Target role", "Cities"];

export default function OnboardingPage() {
  const navigate = useNavigate();
  const profile = useProfile();
  const roles = useRoles();
  const save = useSaveProfile();
  const [step, setStep] = useState(0);
  const [education, setEducation] = useState("");
  const [level, setLevel] = useState<"fresher" | "junior" | "mid">("fresher");
  const [role, setRole] = useState("");
  const [cities, setCities] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (profile.data) {
      setEducation(profile.data.education ?? "");
      setLevel(profile.data.experience_level);
      setRole(profile.data.target_role_slug ?? "");
      setCities(profile.data.preferred_cities);
    }
  }, [profile.data]);

  if (profile.isLoading || roles.isLoading) return <div className="container py-10"><LoadingState /></div>;
  if (profile.error || roles.error) return <div className="container py-10"><ErrorState error={profile.error ?? roles.error} onRetry={() => { void profile.refetch(); void roles.refetch(); }} /></div>;

  const next = async () => {
    const check =
      step === 0
        ? firstError(educationSchema.safeParse({ education, experience_level: level }))
        : step === 1
          ? firstError(roleStepSchema.safeParse({ target_role_slug: role }))
          : firstError(citiesSchema.safeParse({ preferred_cities: cities }));
    setError(check);
    if (check) return;
    if (step < 2) return setStep(step + 1);
    try {
      await save.mutateAsync({ education, experience_level: level, target_role_slug: role, preferred_cities: cities });
      navigate("/resume", { replace: true });
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <div className="min-h-screen">
      <header className="container flex h-16 items-center justify-between">
        <Logo />
        <ThemeToggle />
      </header>
      <main className="container max-w-2xl py-6">
        <ol className="mb-6 flex items-center gap-2" aria-label="Onboarding progress">
          {STEPS.map((label, i) => (
            <li key={label} className="flex flex-1 items-center gap-2" aria-current={i === step ? "step" : undefined}>
              <span
                className={cn(
                  "flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-sm font-semibold",
                  i < step && "border-primary bg-primary text-primary-foreground",
                  i === step && "border-primary text-primary",
                )}
              >
                {i < step ? <Check className="h-4 w-4" aria-hidden /> : i + 1}
              </span>
              <span className={cn("text-sm", i === step ? "font-semibold" : "text-muted-foreground")}>{label}</span>
            </li>
          ))}
        </ol>
        <Card>
          <CardHeader>
            <CardTitle>{["Your education", "Pick a target role", "Where do you want to work?"][step]}</CardTitle>
            <CardDescription>
              {["This helps tailor your roadmap.", "We compare your skills against this role.", "Jobs in these cities get a boost."][step]}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {error && <Alert variant="destructive">{error}</Alert>}
            {step === 0 && (
              <>
                <Field label="Degree / course" hint="e.g. B.Tech Computer Science, 2025">
                  <Input value={education} onChange={(e) => setEducation(e.target.value)} />
                </Field>
                <fieldset className="space-y-2">
                  <legend className="text-sm font-medium">Experience level</legend>
                  <div className="grid gap-2 sm:grid-cols-3">
                    {LEVELS.map((l) => (
                      <label key={l.value} className={cn("flex cursor-pointer items-center gap-2 rounded-md border p-3 text-sm", level === l.value && "border-primary bg-accent")}>
                        <input type="radio" name="level" value={l.value} checked={level === l.value} onChange={() => setLevel(l.value)} className="accent-[hsl(var(--primary))]" />
                        <span>{l.label}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              </>
            )}
            {step === 1 && (
              <fieldset>
                <legend className="sr-only">Target role</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {roles.data?.map((r) => (
                    <label key={r.slug} className={cn("flex cursor-pointer gap-3 rounded-md border p-3", role === r.slug && "border-primary bg-accent")}>
                      <input type="radio" name="role" value={r.slug} checked={role === r.slug} onChange={() => setRole(r.slug)} className="mt-1 accent-[hsl(var(--primary))]" />
                      <span>
                        <span className="block text-sm font-semibold">{r.title}</span>
                        <span className="block text-xs text-muted-foreground">{r.description}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
            {step === 2 && (
              <fieldset>
                <legend className="mb-2 text-sm font-medium">Preferred cities (up to 5)</legend>
                <div className="flex flex-wrap gap-2">
                  {CITIES.map((c) => {
                    const on = cities.includes(c);
                    return (
                      <button
                        key={c}
                        type="button"
                        aria-pressed={on}
                        onClick={() => setCities(on ? cities.filter((x) => x !== c) : [...cities, c])}
                        className={cn("rounded-full border px-4 py-2 text-sm", on ? "border-primary bg-primary text-primary-foreground" : "hover:bg-accent")}
                      >
                        {c}
                      </button>
                    );
                  })}
                </div>
              </fieldset>
            )}
            <div className="flex justify-between gap-2">
              <Button variant="outline" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0}>
                Back
              </Button>
              <Button onClick={next} disabled={save.isPending}>
                {save.isPending && <Loader2 className="animate-spin" />}
                {step < 2 ? "Continue" : "Finish"}
              </Button>
            </div>
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
