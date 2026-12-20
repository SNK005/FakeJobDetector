"use client";

// Reusable controlled form controls with label, hint, character counter and error message.
import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

const control =
  "w-full rounded-lg border bg-input px-3 py-2 text-sm text-foreground shadow-[inset_0_1px_2px_rgba(0,0,0,0.35)] placeholder:text-subtle transition-[border-color,box-shadow,background-color] duration-150 hover:border-border-strong focus:border-primary/60 focus:bg-[#0e150f] focus:outline-none focus:ring-[3px] focus:ring-primary/15 disabled:opacity-60 aria-[invalid=true]:focus:ring-fraud/20";

interface WrapperProps {
  label: string;
  error?: string;
  hint?: ReactNode;
  required?: boolean;
  counter?: { value: number; max: number };
  children: (id: string, describedBy: string | undefined) => ReactNode;
  className?: string;
}

function FieldWrapper({ label, error, hint, required, counter, children, className }: WrapperProps) {
  const id = useId();
  const describedBy = [error ? `${id}-error` : null, hint ? `${id}-hint` : null].filter(Boolean).join(" ") || undefined;
  return (
    <div className={cn("space-y-1.5", className)}>
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="text-[13px] font-medium text-metal">
          {label}
          {required && <span className="ml-0.5 text-fraud" aria-hidden>*</span>}
        </label>
        {counter && (
          <span className={cn("text-xs tabular-nums", counter.value > counter.max ? "text-fraud" : "text-muted-foreground")}>
            {counter.value.toLocaleString()}/{counter.max.toLocaleString()}
          </span>
        )}
      </div>
      {children(id, describedBy)}
      {hint && !error && (
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="text-xs font-medium text-fraud">
          {error}
        </p>
      )}
    </div>
  );
}

type Common = { label: string; error?: string; hint?: ReactNode; maxChars?: number; wrapperClassName?: string };

export function TextField({ label, error, hint, maxChars, wrapperClassName, className, required, ...props }: Common & InputHTMLAttributes<HTMLInputElement>) {
  const value = typeof props.value === "string" ? props.value : "";
  return (
    <FieldWrapper label={label} error={error} hint={hint} required={required} className={wrapperClassName}
      counter={maxChars ? { value: value.length, max: maxChars } : undefined}>
      {(id, describedBy) => (
        <input id={id} aria-invalid={!!error} aria-describedby={describedBy} required={required}
          className={cn(control, "h-10", error ? "border-fraud" : "border-border", className)} {...props} />
      )}
    </FieldWrapper>
  );
}

export function TextAreaField({ label, error, hint, maxChars, wrapperClassName, className, required, ...props }: Common & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const value = typeof props.value === "string" ? props.value : "";
  return (
    <FieldWrapper label={label} error={error} hint={hint} required={required} className={wrapperClassName}
      counter={maxChars ? { value: value.length, max: maxChars } : undefined}>
      {(id, describedBy) => (
        <textarea id={id} aria-invalid={!!error} aria-describedby={describedBy} required={required}
          className={cn(control, "min-h-24 resize-y", error ? "border-fraud" : "border-border", className)} {...props} />
      )}
    </FieldWrapper>
  );
}

export function SelectField({ label, error, hint, wrapperClassName, className, options, ...props }: Common & SelectHTMLAttributes<HTMLSelectElement> & { options: { value: string; label: string }[] }) {
  return (
    <FieldWrapper label={label} error={error} hint={hint} className={wrapperClassName}>
      {(id, describedBy) => (
        <select id={id} aria-invalid={!!error} aria-describedby={describedBy}
          className={cn(control, "h-10", error ? "border-fraud" : "border-border", className)} {...props}>
          {options.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      )}
    </FieldWrapper>
  );
}

export function CheckboxField({ label, description, checked, onChange }: { label: string; description?: string; checked: boolean; onChange: (v: boolean) => void }) {
  const id = useId();
  return (
    <label htmlFor={id} className={cn("flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors focus-within:ring-2 focus-within:ring-primary/30",
      checked ? "border-primary/40 bg-primary/[0.06]" : "border-border bg-input hover:border-border-strong")}>
      <input id={id} type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 size-4 shrink-0 cursor-pointer accent-[var(--color-primary)]" />
      <span>
        <span className={cn("block text-sm font-medium", checked ? "text-foreground" : "text-muted-foreground")}>{label}</span>
        {description && <span className="block text-xs text-muted-foreground">{description}</span>}
      </span>
    </label>
  );
}
