import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { ApiError, api, errorMessage } from "@/api/client";
import type { TokenResponse } from "@/api/types";
import { Field } from "@/components/Field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { registerSchema, type RegisterValues } from "@/lib/validation";
import { useAuthStore } from "@/store/auth";
import { AuthLayout } from "./AuthLayout";

export default function RegisterPage() {
  const setSession = useAuthStore((s) => s.setSession);
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const { register, handleSubmit, formState, setError } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });

  const onSubmit = async ({ name, email, password }: RegisterValues) => {
    setServerError(null);
    try {
      const res = await api<TokenResponse>("/auth/register", { method: "POST", body: { name, email, password } });
      setSession(res.access_token, res.user);
      navigate("/onboarding", { replace: true });
    } catch (e) {
      if (e instanceof ApiError && e.code === "email_taken") setError("email", { message: e.message });
      else if (e instanceof ApiError && e.code === "weak_password") setError("password", { message: e.message });
      else setServerError(errorMessage(e));
    }
  };

  return (
    <AuthLayout title="Create your account" description="Free plan includes 20 AI actions per day.">
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        {serverError && <Alert variant="destructive">{serverError}</Alert>}
        <Field label="Full name" error={formState.errors.name?.message}>
          <Input autoComplete="name" {...register("name")} />
        </Field>
        <Field label="Email" error={formState.errors.email?.message}>
          <Input type="email" autoComplete="email" {...register("email")} />
        </Field>
        <Field label="Password" error={formState.errors.password?.message} hint="At least 8 characters with a letter and a number">
          <Input type="password" autoComplete="new-password" {...register("password")} />
        </Field>
        <Field label="Confirm password" error={formState.errors.confirm?.message}>
          <Input type="password" autoComplete="new-password" {...register("confirm")} />
        </Field>
        <Button type="submit" className="w-full" disabled={formState.isSubmitting}>
          {formState.isSubmitting && <Loader2 className="animate-spin" />} Create account
        </Button>
        <p className="text-center text-sm text-muted-foreground">
          Already registered?{" "}
          <Link to="/login" className="font-medium text-primary underline-offset-4 hover:underline">
            Log in
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
