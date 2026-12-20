"use client";

// Controlled job-posting form with client-side validation (requirement A1).
import { ChevronDown, ChevronUp, ScanSearch, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";

import { CheckboxField, SelectField, TextAreaField, TextField } from "@/components/FormField";
import { Button } from "@/components/ui/Button";
import type { JobPostingInput } from "@/lib/types";
import { LIMITS, hasErrors, validatePosting, type FieldErrors, type PostingField } from "@/lib/validation";

type TextKeys = "title" | "description" | "company_profile" | "requirements" | "benefits" | "location" | "department"
  | "salary_range" | "employment_type" | "required_experience" | "required_education" | "industry" | "function";
type FormState = Record<TextKeys, string> & Pick<JobPostingInput, "telecommuting" | "has_company_logo" | "has_questions">;

export const EMPTY_FORM: FormState = {
  title: "", description: "", company_profile: "", requirements: "", benefits: "", location: "", department: "",
  salary_range: "", employment_type: "", required_experience: "", required_education: "", industry: "", function: "",
  telecommuting: false, has_company_logo: false, has_questions: false,
};

const EXAMPLE: FormState = {
  ...EMPTY_FORM,
  title: "Data Entry Clerk (Work From Home)",
  description: "Earn $5,000 weekly working from home! No experience or interview needed. Start today: send your full name, phone number and bank account details to get your first payment.",
  requirements: "Internet connection and a phone.",
  benefits: "Weekly pay, flexible hours.",
  location: "US, TX, Houston", salary_range: "4000-5000", employment_type: "Part-time", telecommuting: true,
};

const EMPLOYMENT = ["", "Full-time", "Part-time", "Contract", "Temporary", "Other"];
const EXPERIENCE = ["", "Internship", "Entry level", "Associate", "Mid-Senior level", "Director", "Executive", "Not Applicable"];
const EDUCATION = ["", "High School or equivalent", "Associate Degree", "Bachelor's Degree", "Master's Degree", "Doctorate",
  "Certification", "Vocational", "Some College Coursework Completed", "Unspecified"];
const opts = (values: string[]) => values.map((v) => ({ value: v, label: v || "Not specified" }));

/** Converts the form state to the API payload: empty strings become null (= missing, as in training). */
export function toPayload(form: FormState): JobPostingInput {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(form)) out[k] = typeof v === "string" ? v.trim() || null : v;
  return out as unknown as JobPostingInput;
}

function FormSection({ n, title }: { n: string; title: string }) {
  return (
    <legend className="mb-1 flex w-full items-center gap-3 font-mono text-[11px] uppercase tracking-[0.18em] text-subtle">
      <span className="text-primary">{n}</span>
      <span>{title}</span>
      <span aria-hidden className="h-px flex-1 bg-border" />
    </legend>
  );
}

export function PredictionForm({ onSubmit, submitting }: { onSubmit: (payload: JobPostingInput) => Promise<void> | void; submitting: boolean }) {
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [errors, setErrors] = useState<FieldErrors<PostingField>>({});
  const [touched, setTouched] = useState(false);
  const [showMore, setShowMore] = useState(false);

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    const next = { ...form, [key]: value };
    setForm(next);
    if (touched) setErrors(validatePosting(next));
  };
  const text = (key: TextKeys) => ({ value: form[key], onChange: (e: { target: { value: string } }) => set(key, e.target.value) });

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setTouched(true);
    const v = validatePosting(form);
    setErrors(v);
    if (hasErrors(v)) return;
    await onSubmit(toPayload(form));
  };

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-7" aria-label="Job posting">
      <fieldset className="min-w-0 space-y-5">
        <FormSection n="01" title="The posting" />
      <TextField label="Job title" required maxChars={LIMITS.title} placeholder="e.g. Customer Service Representative"
        error={errors.title} {...text("title")} />
      <TextAreaField label="Job description" required maxChars={LIMITS.longText} rows={6}
        placeholder="Paste the full job description…" error={errors.description} {...text("description")} />
      </fieldset>
      <fieldset className="min-w-0 space-y-4">
        <FormSection n="02" title="Key details" />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Location" placeholder="Country, State, City (e.g. US, NY, New York)" {...text("location")} />
        <TextField label="Salary range" placeholder="e.g. 40000-60000" maxChars={LIMITS.salary} error={errors.salary_range} {...text("salary_range")} />
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <CheckboxField label="Remote / telecommuting" checked={form.telecommuting} onChange={(v) => set("telecommuting", v)} />
        <CheckboxField label="Has company logo" checked={form.has_company_logo} onChange={(v) => set("has_company_logo", v)} />
        <CheckboxField label="Has screening questions" checked={form.has_questions} onChange={(v) => set("has_questions", v)} />
      </div>

      </fieldset>

      <div className="overflow-hidden rounded-xl border border-border bg-input/60">
      <button type="button" onClick={() => setShowMore((s) => !s)} aria-expanded={showMore}
        className="flex w-full items-center gap-3 px-4 py-3 text-left text-sm font-medium text-foreground transition-colors hover:bg-elevated/60">
        <span className="font-mono text-[11px] text-primary">03</span>
        <span className="flex-1">{showMore ? "Hide" : "Add"} company profile, requirements, benefits and more <span className="text-muted-foreground">(improves accuracy)</span></span>
        {showMore ? <ChevronUp className="size-4 text-muted-foreground" /> : <ChevronDown className="size-4 text-muted-foreground" />}
      </button>

      {showMore && (
        <div className="space-y-4 border-t border-border p-4">
          <TextAreaField label="Company profile" rows={3} maxChars={LIMITS.longText} error={errors.company_profile} {...text("company_profile")} />
          <TextAreaField label="Requirements" rows={3} maxChars={LIMITS.longText} error={errors.requirements} {...text("requirements")} />
          <TextAreaField label="Benefits" rows={2} maxChars={LIMITS.longText} error={errors.benefits} {...text("benefits")} />
          <div className="grid gap-4 sm:grid-cols-3">
            <SelectField label="Employment type" options={opts(EMPLOYMENT)} {...text("employment_type")} />
            <SelectField label="Required experience" options={opts(EXPERIENCE)} {...text("required_experience")} />
            <SelectField label="Required education" options={opts(EDUCATION)} {...text("required_education")} />
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <TextField label="Industry" placeholder="e.g. Computer Software" {...text("industry")} />
            <TextField label="Function" placeholder="e.g. Engineering" {...text("function")} />
            <TextField label="Department" placeholder="e.g. Sales" {...text("department")} />
          </div>
        </div>
      )}
      </div>

      <div className="flex flex-col-reverse gap-3 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex gap-2">
          <Button type="button" variant="ghost" onClick={() => { setForm(EXAMPLE); setErrors({}); setShowMore(true); }}>
            <Sparkles className="size-4" aria-hidden /> Try an example
          </Button>
          <Button type="button" variant="ghost" onClick={() => { setForm(EMPTY_FORM); setErrors({}); setTouched(false); }}>
            Clear
          </Button>
        </div>
        <Button type="submit" size="lg" loading={submitting}>
          {!submitting && <ScanSearch className="size-5" aria-hidden />}
          {submitting ? "Analysing…" : "Analyse posting"}
        </Button>
      </div>
    </form>
  );
}
