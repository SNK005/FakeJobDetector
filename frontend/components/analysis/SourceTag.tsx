import { cn } from "@/lib/utils";

const TONES = {
  model: { label: "Source: ML model", cls: "border-primary/30 bg-primary/[0.07] text-primary", dot: "bg-primary" },
  rules: { label: "Source: hand-written rules", cls: "border-warning/30 bg-warning/[0.07] text-warning", dot: "bg-warning" },
  guidance: { label: "Guidance", cls: "border-border-strong bg-elevated text-metal", dot: "bg-metal" },
} as const;

/** Small label that says where an analysis section comes from, so model output and rule output never blur. */
export function SourceTag({ source, className }: { source: keyof typeof TONES; className?: string }) {
  const t = TONES[source];
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.12em]", t.cls, className)}>
      <span className={cn("size-1.5 rounded-full", t.dot)} aria-hidden />
      {t.label}
    </span>
  );
}

/** Coloured hairline across the top edge of an analysis card. */
export function TopLine({ source }: { source: keyof typeof TONES }) {
  return (
    <span aria-hidden className={cn("absolute inset-x-0 top-0 h-px rounded-t-xl",
      source === "model" ? "hairline-lime" : source === "rules" ? "bg-gradient-to-r from-transparent via-warning/60 to-transparent" : "bg-gradient-to-r from-transparent via-metal/30 to-transparent")} />
  );
}
