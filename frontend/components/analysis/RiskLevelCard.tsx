import { Gauge, Flag } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { SourceTag, TopLine } from "@/components/analysis/SourceTag";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import type { PredictionAnalysis, RiskLevel } from "@/lib/types";
import { cn, pct } from "@/lib/utils";

const TONE: Record<RiskLevel, "genuine" | "warning" | "fraud"> = { low: "genuine", uncertain: "warning", high: "fraud" };
const BAR: Record<RiskLevel, string> = { low: "bg-genuine", uncertain: "bg-warning", high: "bg-fraud" };
const TEXT: Record<RiskLevel, string> = { low: "text-genuine", uncertain: "text-warning", high: "text-fraud" };

/** Risk category from the model's probability only. The rule-based review flag is shown in a separate box. */
export function RiskLevelCard({ risk, manualReview }: { risk: PredictionAnalysis["risk"]; manualReview: PredictionAnalysis["manual_review"] }) {
  const { low_below: low, high_from: high } = risk.bands;
  return (
    <Card>
      <TopLine source="model" />
      <CardHeader title="Risk level" description="Based only on the model's fraud probability" icon={<Gauge className="size-5" aria-hidden />}
        action={<SourceTag source="model" />} />
      <CardBody className="space-y-4">
        <div>
          <div className="mb-3 flex items-end justify-between gap-3">
            <div>
              <p className="text-xs text-subtle">Fraud probability</p>
              <p className={cn("font-display text-3xl font-semibold tabular-nums", TEXT[risk.level])}>{pct(risk.probability)}</p>
            </div>
            <Badge tone={TONE[risk.level]} className="mb-1">{risk.label}</Badge>
          </div>
          {/* three bands: Low | Manual review / Uncertain | High */}
          <div className="relative flex h-2.5 gap-0.5 rounded-full" aria-hidden>
            <div className="rounded-l-full bg-genuine/25" style={{ width: `${low * 100}%` }} />
            <div className="bg-warning/25" style={{ width: `${(high - low) * 100}%` }} />
            <div className="flex-1 rounded-r-full bg-fraud/25" />
            <div className={cn("absolute -top-1 h-4.5 w-1.5 -translate-x-1/2 rounded-full ring-[3px] ring-card shadow-[0_0_12px_rgba(255,255,255,0.35)]", BAR[risk.level])}
              style={{ left: `${Math.min(Math.max(risk.probability, 0.01), 0.99) * 100}%` }} />
          </div>
          <div className="mt-2 grid grid-cols-3 gap-1 text-[11px] text-subtle">
            <span>Low &lt; {pct(low, 0)}</span>
            <span className="text-center">Uncertain {pct(low, 0)}–{pct(high, 2)}</span>
            <span className="text-right">High ≥ {pct(high, 2)}</span>
          </div>
        </div>
        <p className="text-sm leading-relaxed text-foreground/90">{risk.description}</p>
        <div className={cn("rounded-lg border p-3 text-sm",
          manualReview.recommended ? "border-warning/35 bg-warning/[0.07]" : "border-dashed border-border-strong bg-elevated/40")}>
          <p className="flex items-center gap-1.5 font-medium text-warning">
            <Flag className="size-4" aria-hidden /> Rule-based check (separate from the model)
          </p>
          <p className="mt-1 text-muted-foreground">
            {manualReview.recommended
              ? <><span className="font-semibold text-warning">Manual review recommended.</span> {manualReview.reason}</>
              : "No serious rule-based warning signs were found. This does not change the risk level above."}
          </p>
        </div>
      </CardBody>
    </Card>
  );
}
