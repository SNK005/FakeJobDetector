"use client";

import { Eye, EyeOff, LogIn } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthCard } from "@/components/AuthCard";
import { TextField } from "@/components/FormField";
import { Alert } from "@/components/StateViews";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/lib/api";
import { safeNext } from "@/lib/routes";
import { hasErrors, validateLogin, type FieldErrors, type LoginField } from "@/lib/validation";

export function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const expired = params.get("expired") === "1";

  const [values, setValues] = useState<Record<LoginField, string>>({ username: "", password: "" });
  const [errors, setErrors] = useState<FieldErrors<LoginField>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const update = (field: LoginField, value: string) => {
    setValues((v) => ({ ...v, [field]: value }));
    if (errors[field]) setErrors((e) => ({ ...e, [field]: undefined }));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const v = validateLogin(values);
    setErrors(v);
    if (hasErrors(v)) return;
    setSubmitting(true);
    setFormError(null);
    try {
      await login(values.username.trim(), values.password);
      router.replace(next);
      router.refresh();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Login failed. Please try again.");
      setSubmitting(false);
    }
  };

  return (
    <AuthCard title="Welcome back" subtitle="Log in to analyse job postings"
      footer={<>No account yet? <Link href={`/register${next !== "/dashboard" ? `?next=${encodeURIComponent(next)}` : ""}`} className="font-medium text-primary hover:underline">Create one</Link></>}>
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {expired && !formError && <Alert tone="info">Your session has expired. Please log in again.</Alert>}
        {formError && <Alert>{formError}</Alert>}
        <TextField label="Username or email" autoComplete="username" autoFocus value={values.username}
          onChange={(e) => update("username", e.target.value)} error={errors.username} />
        <div className="relative">
          <TextField label="Password" type={showPassword ? "text" : "password"} autoComplete="current-password"
            value={values.password} onChange={(e) => update("password", e.target.value)} error={errors.password} className="pr-10" />
          <button type="button" onClick={() => setShowPassword((s) => !s)} aria-label={showPassword ? "Hide password" : "Show password"}
            className="absolute right-2 top-[2.05rem] rounded p-1 text-muted-foreground hover:text-foreground">
            {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
          </button>
        </div>
        <Button type="submit" className="w-full" size="lg" loading={submitting}>
          {!submitting && <LogIn className="size-4" aria-hidden />} Log in
        </Button>
      </form>
    </AuthCard>
  );
}
