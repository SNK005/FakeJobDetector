import { Info } from "lucide-react";

import { ModelEvidenceCard } from "@/components/analysis/ModelEvidenceCard";
import { RiskLevelCard } from "@/components/analysis/RiskLevelCard";
import { SafetyGuidanceCard } from "@/components/analysis/SafetyGuidanceCard";
import { WarningSignsCard } from "@/components/analysis/WarningSignsCard";
import type { Prediction } from "@/lib/types";
import { cn } from "@/lib/utils";

/** The four analysis sections of one prediction, or a notice for older predictions saved without them. */
export function PredictionAnalysisView({ prediction, className }: { prediction: Prediction; className?: string }) {
  const a = prediction.analysis;
  if (!a) {
    return (
      <p className={cn("flex items-start gap-2 rounded-lg border border-dashed border-border-strong bg-elevated/30 p-3 text-sm text-muted-foreground", className)}>
        <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
        Detailed analysis is not available for this older prediction. It was saved before risk levels, model evidence,
        warning signs and safety guidance were added. Its result above is unchanged.
      </p>
    );
  }
  return (
    <div className={cn("grid items-start gap-5 lg:grid-cols-2", className)}>
      <RiskLevelCard risk={a.risk} manualReview={a.manual_review} />
      <WarningSignsCard check={a.warnings} input={prediction.input} />
      <ModelEvidenceCard explanation={a.explanation} />
      <SafetyGuidanceCard guidance={a.guidance} />
    </div>
  );
}
