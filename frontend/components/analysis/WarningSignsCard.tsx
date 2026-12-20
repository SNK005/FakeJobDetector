import { ListChecks, TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { SourceTag, TopLine } from "@/components/analysis/SourceTag";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import type { JobPostingInput, RuleCheck, RuleWarning } from "@/lib/types";

const FIELD_LABELS: Record<string, string> = {
  title: "Title", company_profile: "Company profile", description: "Description", requirements: "Requirements", benefits: "Benefits",
};
const CONTEXT = 60;

/** The posting text around a rule match, with the matched phrase highlighted. */
export function MatchExcerpt({ text, start, end }: { text: string; start: number; end: number }) {
  if (!text || start < 0 || end > text.length || text.slice(start, end) === "") return null;
  const from = Math.max(0, start - CONTEXT);
  const to = Math.min(text.length, end + CONTEXT);
  return (
    <p className="mt-2 break-words rounded-md border border-border bg-input px-2.5 py-1.5 font-mono text-[11.5px] leading-relaxed text-muted-foreground">
      {from > 0 && "…"}{text.slice(from, start)}
      <mark className="rounded bg-warning/25 px-0.5 text-[#ffe2a6] ring-1 ring-warning/40">{text.slice(start, end)}</mark>
      {text.slice(end, to)}{to < text.length && "…"}
    </p>
  );
}

function fieldText(input: JobPostingInput, field: string): string {
  const v = (input as unknown as Record<string, unknown>)[field];
  return typeof v === "string" ? v : "";
}

function WarningRow({ w, input }: { w: RuleWarning; input: JobPostingInput }) {
  return (
    <li className="rounded-lg border border-border border-l-2 bg-input/40 p-3 data-[sev=high]:border-l-fraud/70 data-[sev=medium]:border-l-warning/70" data-sev={w.severity}>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={w.severity === "high" ? "fraud" : "warning"}>{w.severity === "high" ? "Serious" : "Check"}</Badge>
        <span className="text-sm font-medium text-foreground">{w.title}</span>
        <span className="text-xs text-subtle">in {FIELD_LABELS[w.field] ?? w.field}</span>
      </div>
      <MatchExcerpt text={fieldText(input, w.field)} start={w.start} end={w.end} />
      <p className="mt-1.5 text-xs text-muted-foreground">{w.explanation}</p>
    </li>
  );
}

/** Rule-based warning signs. Kept visually and textually separate from the model evidence. */
export function WarningSignsCard({ check, input }: { check: RuleCheck; input: JobPostingInput }) {
  return (
    <Card>
      <TopLine source="rules" />
      <CardHeader title="Warning signs (rule-based, not used by the model)" icon={<TriangleAlert className="size-5" aria-hidden />} iconTone="warning"
        action={<SourceTag source="rules" />}
        description="Hand-written rules based on public job-scam guidance. A match is not the reason for the model's score." />
      <CardBody className="space-y-3">
        {check.warnings.length === 0 ? (
          <p className="flex items-center gap-2 rounded-lg border border-dashed border-border-strong bg-elevated/30 p-3 text-sm text-muted-foreground">
            <ListChecks className="size-4 text-genuine" aria-hidden /> No rule-based warning signs were found in the text.
          </p>
        ) : (
          <ul className="space-y-2">{check.warnings.map((w) => <WarningRow key={`${w.rule_id}-${w.field}-${w.start}`} w={w} input={input} />)}</ul>
        )}
        {check.ignored_negated.length > 0 && (
          <details className="rounded-lg border border-border bg-elevated/30 p-3 text-sm">
            <summary className="cursor-pointer text-muted-foreground marker:text-warning hover:text-foreground">
              {check.ignored_negated.length} negated mention{check.ignored_negated.length > 1 ? "s" : ""} ignored
            </summary>
            <ul className="mt-2 space-y-1.5">
              {check.ignored_negated.map((w) => (
                <li key={`neg-${w.rule_id}-${w.field}-${w.start}`} className="text-xs text-muted-foreground">
                  “{w.title}” was not counted because the text negates it:
                  <MatchExcerpt text={fieldText(input, w.field)} start={w.start} end={w.end} />
                </li>
              ))}
            </ul>
          </details>
        )}
        <p className="text-xs text-subtle">
          Rules can miss warning signs or match harmless text. No match does not mean a posting is safe.
        </p>
      </CardBody>
    </Card>
  );
}
