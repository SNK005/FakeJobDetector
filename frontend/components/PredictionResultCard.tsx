import { CheckCircle2, ShieldAlert } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import type { PredictionResult } from "@/lib/types";
import { cn, pct } from "@/lib/utils";

/** Shows a prediction: verdict, fraud probability gauge against the decision threshold, confidence. */
export function PredictionResultCard({ result, title }: { result: PredictionResult; title?: string }) {
  const fraud = result.is_fraudulent;
  return (
    <Card className={cn("overflow-hidden", fraud ? "border-fraud/35" : "border-genuine/30")} aria-live="polite">
      <div className={cn("relative flex items-center gap-3 overflow-hidden px-5 py-5",
        fraud ? "bg-gradient-to-br from-fraud/[0.16] via-fraud/[0.05] to-transparent" : "bg-gradient-to-br from-genuine/[0.14] via-genuine/[0.04] to-transparent")}>
        <span className={cn("grid size-12 shrink-0 place-items-center rounded-xl border",
          fraud ? "border-fraud/40 bg-fraud/10 shadow-[0_0_30px_-8px_rgba(255,107,125,0.6)]" : "border-genuine/40 bg-genuine/10 shadow-[0_0_30px_-8px_rgba(79,227,161,0.55)]")}>
          {fraud ? <ShieldAlert className="size-6 text-fraud" aria-hidden /> : <CheckCircle2 className="size-6 text-genuine" aria-hidden />}
        </span>
        <div className="min-w-0">
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-subtle">Model verdict</p>
          <p className={cn("font-display text-xl font-semibold", fraud ? "text-fraud" : "text-genuine")}>
            {fraud ? "Likely fraudulent" : "Likely genuine"}
          </p>
          {title && <p className="line-clamp-1 text-sm text-muted-foreground">{title}</p>}
        </div>
        <Badge tone={fraud ? "fraud" : "genuine"} className="ml-auto self-start">{result.label}</Badge>
      </div>
      <div className="space-y-5 p-5">
        <div>
          <div className="mb-2 flex items-baseline justify-between text-sm">
            <span className="font-medium text-metal">Fraud probability</span>
            <span className="font-display text-2xl font-semibold tabular-nums text-foreground">{pct(result.fraud_probability)}</span>
          </div>
          <div className="relative h-2.5 rounded-full bg-elevated ring-1 ring-inset ring-border" role="meter" aria-valuemin={0} aria-valuemax={100}
            aria-valuenow={Math.round(result.fraud_probability * 100)} aria-label="Fraud probability">
            <div className={cn("h-2.5 rounded-full", fraud ? "bg-gradient-to-r from-fraud/60 to-fraud" : "bg-gradient-to-r from-genuine/50 to-genuine")}
              style={{ width: `${result.fraud_probability * 100}%` }} />
            <div className="absolute -top-1.5 h-5.5 w-0.5 rounded-full bg-foreground shadow-[0_0_0_2px_var(--color-card)]" style={{ left: `${result.threshold * 100}%` }} title="Decision threshold" />
          </div>
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
            Postings at or above the threshold of {pct(result.threshold)} (marked line, tuned by cross-validation) are flagged as fraudulent.
          </p>
        </div>
        <dl className="grid grid-cols-2 gap-3 text-sm">
          <div className="rounded-lg border border-border bg-elevated/50 p-3">
            <dt className="text-xs text-subtle">Confidence</dt>
            <dd className="mt-0.5 font-semibold tabular-nums">{pct(result.confidence)}</dd>
          </div>
          <div className="rounded-lg border border-border bg-elevated/50 p-3">
            <dt className="text-xs text-subtle">Model version</dt>
            <dd className="mt-0.5 truncate font-mono text-xs text-metal" title={result.model_version}>{result.model_version}</dd>
          </div>
        </dl>
        <p className="text-xs leading-relaxed text-subtle">
          This is a statistical estimate, not a guarantee. The model catches about 56% of fraudulent postings in testing, so always verify suspicious offers independently.
        </p>
      </div>
    </Card>
  );
}
