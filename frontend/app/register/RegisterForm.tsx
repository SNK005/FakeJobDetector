"use client";

import { Check, Circle, UserPlus } from "lucide-react";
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
import { cn } from "@/lib/utils";
import { hasErrors, passwordChecks, validateRegister, type FieldErrors, type RegisterField } from "@/lib/validation";

export function RegisterForm() {
  const { register } = useAuth();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));

  const [values, setValues] = useState<Record<RegisterField, string>>({ username: "", email: "", password: "", confirm: "" });
  const [errors, setErrors] = useState<FieldErrors<RegisterField>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const checks = passwordChecks(values.password, values.username);

  const update = (field: RegisterField, value: string) => {
    setValues((v) => ({ ...v, [field]: value }));
    if (errors[field]) setErrors((e) => ({ ...e, [field]: undefined }));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const v = validateRegister(values);
    setErrors(v);
    if (hasErrors(v)) return;
    setSubmitting(true);
    setFormError(null);
    try {
      await register(values.username.trim(), values.email.trim(), values.password);
      router.replace(next);
      router.refresh();
    } catch (err) {
      if (err instanceof ApiError) {
        // Map backend field errors (422) back onto the form fields.
        const fieldErrors: FieldErrors<RegisterField> = {};
        for (const d of err.details ?? []) {
          const f = d.field.split(".").pop() as RegisterField;
          if (["username", "email", "password"].includes(f)) fieldErrors[f] = d.message;
        }
        setErrors(fieldErrors);
        setFormError(err.message);
      } else {
        setFormError("Registration failed. Please try again.");
      }
      setSubmitting(false);
    }
  };

  return (
    <AuthCard title="Create your account" subtitle="Free, and your predictions stay private"
      footer={<>Already registered? <Link href="/login" className="font-medium text-primary hover:underline">Log in</Link></>}>
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {formError && <Alert>{formError}</Alert>}
        <TextField label="Username" autoComplete="username" autoFocus required value={values.username}
          onChange={(e) => update("username", e.target.value)} error={errors.username}
          hint="3–30 characters: letters, digits, '_', '.' or '-'" />
        <TextField label="Email" type="email" autoComplete="email" required value={values.email}
          onChange={(e) => update("email", e.target.value)} error={errors.email} />
        <TextField label="Password" type="password" autoComplete="new-password" required value={values.password}
          onChange={(e) => update("password", e.target.value)} error={errors.password} />
        <ul className="grid grid-cols-1 gap-1 text-xs sm:grid-cols-2" aria-label="Password requirements">
          {checks.map((c) => (
            <li key={c.label} className={cn("flex items-center gap-1.5", c.ok ? "text-genuine" : "text-muted-foreground")}>
              {c.ok ? <Check className="size-3.5" aria-hidden /> : <Circle className="size-3" aria-hidden />}
              {c.label}
              <span className="sr-only">{c.ok ? "(met)" : "(not met)"}</span>
            </li>
          ))}
        </ul>
        <TextField label="Confirm password" type="password" autoComplete="new-password" required value={values.confirm}
          onChange={(e) => update("confirm", e.target.value)} error={errors.confirm} />
        <Button type="submit" className="w-full" size="lg" loading={submitting}>
          {!submitting && <UserPlus className="size-4" aria-hidden />} Create account
        </Button>
      </form>
    </AuthCard>
  );
}
