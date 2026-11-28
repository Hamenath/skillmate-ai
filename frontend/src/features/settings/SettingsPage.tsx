import { useQueryClient } from "@tanstack/react-query";
import { Download, Loader2, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage } from "@/api/client";
import { useProfile, useRoles, useSaveProfile } from "@/api/hooks";
import { Field } from "@/components/Field";
import { ErrorState, LoadingState, PageHeader } from "@/components/States";
import { toast } from "@/lib/toast";
import { Alert } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { citiesSchema, educationSchema, firstError } from "@/lib/validation";
import { useAuthStore } from "@/store/auth";

const CITIES = ["Chennai", "Bangalore", "Hyderabad", "Pune", "Remote"];

export default function SettingsPage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const clear = useAuthStore((s) => s.clear);
  const user = useAuthStore((s) => s.user);
  const profile = useProfile();
  const roles = useRoles();
  const save = useSaveProfile();
  const [education, setEducation] = useState("");
  const [level, setLevel] = useState<"fresher" | "junior" | "mid">("fresher");
  const [role, setRole] = useState("");
  const [cities, setCities] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState("");
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (!profile.data) return;
    setEducation(profile.data.education ?? "");
    setLevel(profile.data.experience_level);
    setRole(profile.data.target_role_slug ?? "");
    setCities(profile.data.preferred_cities);
  }, [profile.data]);

  if (profile.isLoading) return <LoadingState />;
  if (profile.error) return <ErrorState error={profile.error} onRetry={() => profile.refetch()} />;

  const onSave = async () => {
    const err = firstError(educationSchema.safeParse({ education, experience_level: level })) ?? firstError(citiesSchema.safeParse({ preferred_cities: cities }));
    setError(err);
    if (err) return;
    try {
      await save.mutateAsync({ education, experience_level: level, target_role_slug: role || null, preferred_cities: cities });
      toast.success("Profile saved");
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const exportData = async () => {
    try {
      const data = await api<unknown>("/users/me/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "skillmate-export.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  const deleteAccount = async () => {
    setDeleting(true);
    try {
      await api("/users/me", { method: "DELETE" });
      clear();
      qc.clear();
      navigate("/", { replace: true });
    } catch (e) {
      toast.error(errorMessage(e));
      setDeleting(false);
    }
  };

  const p = profile.data!;
  return (
    <>
      <PageHeader title="Settings" description={user?.email} />
      <div className="space-y-6">
        <Card>
          <CardHeader><CardTitle>Profile</CardTitle><CardDescription>Used to tailor gap analysis, roadmaps and job matches.</CardDescription></CardHeader>
          <CardContent className="space-y-4">
            {error && <Alert variant="destructive">{error}</Alert>}
            <Field label="Education"><Input value={education} onChange={(e) => setEducation(e.target.value)} /></Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Experience level">
                <select value={level} onChange={(e) => setLevel(e.target.value as typeof level)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
                  <option value="fresher">Fresher / student</option><option value="junior">Junior (1–3 yrs)</option><option value="mid">Mid (3–5 yrs)</option>
                </select>
              </Field>
              <Field label="Target role">
                <select value={role} onChange={(e) => setRole(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
                  {roles.data?.map((r) => <option key={r.slug} value={r.slug}>{r.title}</option>)}
                </select>
              </Field>
            </div>
            <fieldset>
              <legend className="mb-2 text-sm font-medium">Preferred cities</legend>
              <div className="flex flex-wrap gap-2">
                {CITIES.map((c) => {
                  const on = cities.includes(c);
                  return (
                    <button key={c} type="button" aria-pressed={on} onClick={() => setCities(on ? cities.filter((x) => x !== c) : [...cities, c])}
                      className={on ? "rounded-full border border-primary bg-primary px-3 py-1.5 text-sm text-primary-foreground" : "rounded-full border px-3 py-1.5 text-sm hover:bg-accent"}>
                      {c}
                    </button>
                  );
                })}
              </div>
            </fieldset>
            <p className="text-sm text-muted-foreground">AI usage today: {p.llm_calls_today}/{p.llm_daily_quota} ({user?.plan} plan)</p>
            <Button onClick={onSave} disabled={save.isPending}>{save.isPending && <Loader2 className="animate-spin" />}Save profile</Button>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Your data</CardTitle><CardDescription>Download everything we store about you as JSON. We never train models on your data.</CardDescription></CardHeader>
          <CardContent><Button variant="outline" onClick={exportData}><Download />Export my data</Button></CardContent>
        </Card>
        <Card className="border-destructive/50">
          <CardHeader><CardTitle>Delete account</CardTitle><CardDescription>Permanently deletes your account, resumes, files, roadmaps and interview history. This cannot be undone.</CardDescription></CardHeader>
          <CardContent>
            <AlertDialog onOpenChange={() => setConfirm("")}>
              <AlertDialogTrigger asChild><Button variant="destructive"><Trash2 />Delete my account</Button></AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogTitle>Delete your account?</AlertDialogTitle>
                <AlertDialogDescription>All your data and uploaded files will be permanently removed. Type DELETE to confirm.</AlertDialogDescription>
                <Field label="Confirmation"><Input value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="off" /></Field>
                <div className="flex justify-end gap-2">
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction disabled={confirm !== "DELETE" || deleting} onClick={(e) => { e.preventDefault(); void deleteAccount(); }}>
                    {deleting && <Loader2 className="animate-spin" />}Delete forever
                  </AlertDialogAction>
                </div>
              </AlertDialogContent>
            </AlertDialog>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
