import { BrainCircuit } from "lucide-react";
import { useId } from "react";

import { SourceTag, TopLine } from "@/components/analysis/SourceTag";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import type { FeatureContribution, ModelExplanation } from "@/lib/types";
import { cn, pct } from "@/lib/utils";

const fmt = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(3)}`;

function ContributionList({ items, max, direction }: { items: FeatureContribution[]; max: number; direction: "up" | "down" }) {
  if (!items.length) return <p className="text-sm text-muted-foreground">No features pushed the score this way.</p>;
  return (
    <ul className="space-y-3">
      {items.map((it) => (
        <li key={it.feature} className="text-sm">
          <div className="flex items-baseline justify-between gap-3">
            <span className="min-w-0 break-words text-foreground/90" title={it.feature}>{it.label}</span>
            <span className={cn("shrink-0 font-mono text-xs tabular-nums", direction === "up" ? "text-fraud" : "text-genuine")}>{fmt(it.contribution)}</span>
          </div>
          <div className="mt-1.5 h-1 rounded-full bg-elevated" aria-hidden>
            <div className={cn("h-1 rounded-full", direction === "up" ? "bg-gradient-to-r from-fraud/50 to-fraud" : "bg-gradient-to-r from-genuine/40 to-genuine")}
              style={{ width: `${Math.max((Math.abs(it.contribution) / max) * 100, 2)}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** Model evidence: the exact contributions of the saved linear SVM models. Never mixes in rule-based warnings. */
export function ModelEvidenceCard({ explanation }: { explanation: ModelExplanation | null }) {
  return (
    <Card>
      <TopLine source="model" />
      <CardHeader title="Model evidence" icon={<BrainCircuit className="size-5" aria-hidden />} action={<SourceTag source="model" />}
        description="The features that moved the linear SVM's score for this posting, from the model's own learned weights" />
      <CardBody className="space-y-5">
        {!explanation ? (
          <p className="text-sm text-muted-foreground">The model explanation could not be computed for this prediction. The prediction itself is unaffected.</p>
        ) : (
          <Evidence e={explanation} />
        )}
      </CardBody>
    </Card>
  );
}

function Evidence({ e }: { e: ModelExplanation }) {
  const id = useId();
  const max = Math.max(...[...e.towards_fraudulent, ...e.towards_genuine].map((i) => Math.abs(i.contribution)), 1e-9);
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2">
        <section aria-labelledby={`${id}-up`} className="rounded-lg border border-border bg-input/50 p-4">
          <h3 id={`${id}-up`} className="mb-3 flex items-center gap-2 text-sm font-semibold text-fraud"><span className="size-1.5 rounded-full bg-fraud" aria-hidden />Pushed towards “fraudulent”</h3>
          <ContributionList items={e.towards_fraudulent} max={max} direction="up" />
        </section>
        <section aria-labelledby={`${id}-down`} className="rounded-lg border border-border bg-input/50 p-4">
          <h3 id={`${id}-down`} className="mb-3 flex items-center gap-2 text-sm font-semibold text-genuine"><span className="size-1.5 rounded-full bg-genuine" aria-hidden />Pushed towards “genuine”</h3>
          <ContributionList items={e.towards_genuine} max={max} direction="down" />
        </section>
      </div>
      <dl className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
        {[["Base score", e.base_score], ["Shown features", e.total_score - e.base_score - e.other_features_contribution],
          ["Other features", e.other_features_contribution], ["Total score", e.total_score]].map(([k, v]) => (
          <div key={k as string} className={cn("rounded-lg border p-2.5", k === "Total score" ? "border-primary/30 bg-primary/[0.06]" : "border-border bg-elevated/50")}>
            <dt className="text-subtle">{k}</dt>
            <dd className="font-mono font-semibold tabular-nums">{fmt(v as number)}</dd>
          </div>
        ))}
      </dl>
      <details className="group rounded-lg border border-border bg-elevated/30 p-3 text-sm open:bg-elevated/50">
        <summary className="cursor-pointer font-medium text-metal marker:text-primary hover:text-foreground">How to read this (limitations)</summary>
        <div className="mt-2 space-y-2 text-muted-foreground">
          <p>
            Numbers are contributions to the model score: the average of the three calibrated linear SVMs&apos; scores. Positive values push
            towards “fraudulent”, negative towards “genuine”. Base score + all contributions = total score exactly.
          </p>
          <ul className="list-disc space-y-1 pl-5">
            {e.limitations.map((l) => <li key={l}>{l}</li>)}
          </ul>
          <p>
            The three models give probabilities of {e.models.map((m) => pct(m.probability)).join(", ")}; their average,{" "}
            {pct(e.probability_from_models, 2)}, is the reported fraud probability. {e.n_active_features} features were active in this posting.
          </p>
        </div>
      </details>
    </>
  );
}
