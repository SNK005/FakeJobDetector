import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/** Merge Tailwind class names (shadcn/ui convention). */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined || Number.isNaN(v) ? "–" : `${(v * 100).toFixed(digits)}%`;

export const num = (v: number | null | undefined, digits = 3) =>
  v === null || v === undefined || Number.isNaN(v) ? "–" : v.toFixed(digits);

export const int = (v: number | null | undefined) => (v === null || v === undefined ? "–" : v.toLocaleString("en-US"));

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "–";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "–"
    : d.toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export const MODEL_LABELS: Record<string, string> = {
  linear_svm_balanced: "Linear SVM (balanced, calibrated)",
  logreg_balanced_c10: "Logistic regression (C=10, balanced)",
  logreg_balanced_c1: "Logistic regression (C=1, balanced)",
  logreg_unweighted: "Logistic regression (unweighted baseline)",
  random_forest_balanced: "Random forest (balanced)",
};

export const modelLabel = (name: string) => MODEL_LABELS[name] ?? name;
