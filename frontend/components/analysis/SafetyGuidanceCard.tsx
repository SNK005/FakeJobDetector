import { ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { SourceTag, TopLine } from "@/components/analysis/SourceTag";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import type { SafetyGuidance } from "@/lib/types";

const TRIGGER = { rule: { label: "From a warning sign", tone: "warning" }, risk: { label: "From the risk level", tone: "info" },
  general: { label: "General", tone: "neutral" } } as const;

/** Practical safety steps selected from the rule-based warnings and the model's risk level. */
export function SafetyGuidanceCard({ guidance }: { guidance: SafetyGuidance }) {
  return (
    <Card>
      <TopLine source="guidance" />
      <CardHeader title="Job-seeker safety guidance" icon={<ShieldCheck className="size-5" aria-hidden />} iconTone="metal"
        action={<SourceTag source="guidance" />}
        description="Practical steps based on the warning signs found and the risk level" />
      <CardBody className="space-y-3">
        <ol className="relative space-y-4 before:absolute before:bottom-2 before:left-3 before:top-2 before:w-px before:bg-border">
          {guidance.items.map((g, i) => (
            <li key={`${g.trigger}-${g.title}`} className="flex gap-3">
              <span className="relative flex size-6 shrink-0 items-center justify-center rounded-full border border-border-strong bg-elevated font-mono text-[11px] font-semibold text-metal">{i + 1}</span>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-medium text-foreground">{g.title}</span>
                  <Badge tone={TRIGGER[g.trigger].tone}>{TRIGGER[g.trigger].label}</Badge>
                </div>
                <p className="mt-0.5 text-sm text-muted-foreground">{g.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <p className="border-t border-border pt-3 text-xs text-subtle">
          {guidance.note} Sources:{" "}
          {Object.entries(guidance.sources).map(([k, s], i) => (
            <span key={k}>{i > 0 && "; "}<a href={s.url} target="_blank" rel="noopener noreferrer" className="text-metal underline decoration-border-strong underline-offset-2 hover:text-primary hover:decoration-primary">{s.name}</a></span>
          ))}.
        </p>
      </CardBody>
    </Card>
  );
}
