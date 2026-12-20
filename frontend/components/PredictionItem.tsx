"use client";

// One prediction in the history list, with feedback editing (PUT) and deletion (DELETE).
import { Check, ChevronDown, MessageSquare, Pencil, Trash2, X } from "lucide-react";
import { useState } from "react";

import { PredictionAnalysisView } from "@/components/analysis/PredictionAnalysisView";
import { SelectField, TextAreaField } from "@/components/FormField";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import type { Label, Prediction } from "@/lib/types";
import { LIMITS } from "@/lib/validation";
import { cn, formatDate, pct } from "@/lib/utils";

const RISK_TONE = { low: "genuine", uncertain: "warning", high: "fraud" } as const;

interface Props {
  prediction: Prediction;
  onSave: (id: string, feedback: Label | null, notes: string | null) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  showUser?: boolean;
}

export function PredictionItem({ prediction: p, onSave, onDelete, showUser = false }: Props) {
  const [editing, setEditing] = useState(false);
  const [feedback, setFeedback] = useState<string>(p.feedback ?? "");
  const [notes, setNotes] = useState(p.notes ?? "");
  const [busy, setBusy] = useState<"save" | "delete" | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showDetails, setShowDetails] = useState(false);
  const fraud = p.result.is_fraudulent;

  const save = async () => {
    if (notes.length > LIMITS.notes) return setError(`Notes must be at most ${LIMITS.notes} characters.`);
    setBusy("save");
    setError(null);
    try {
      await onSave(p.id, (feedback || null) as Label | null, notes.trim() || null);
      setEditing(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save.");
    } finally {
      setBusy(null);
    }
  };

  const remove = async () => {
    setBusy("delete");
    setError(null);
    try {
      await onDelete(p.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not delete.");
      setBusy(null);
      setConfirmDelete(false);
    }
  };

  return (
    <Card className="overflow-hidden p-4 transition-colors hover:border-border-strong sm:p-5">
      <span aria-hidden className={cn("absolute inset-y-0 left-0 w-0.5", fraud ? "bg-gradient-to-b from-fraud/80 to-fraud/10" : "bg-gradient-to-b from-genuine/70 to-genuine/10")} />
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={fraud ? "fraud" : "genuine"}>{fraud ? "Fraudulent" : "Genuine"}</Badge>
            <span className="text-sm tabular-nums text-muted-foreground">fraud probability <span className="font-semibold text-foreground">{pct(p.result.fraud_probability)}</span></span>
            {p.analysis && <Badge tone={RISK_TONE[p.analysis.risk.level]}>{p.analysis.risk.label}</Badge>}
            {p.analysis?.manual_review.recommended && <Badge tone="warning">Rule check: manual review</Badge>}
            {p.feedback && (
              <Badge tone={p.feedback === p.result.label ? "info" : "warning"}>
                You said: {p.feedback}
              </Badge>
            )}
          </div>
          <h3 className="mt-3 truncate text-[17px] font-semibold text-foreground" title={p.input.title}>{p.input.title}</h3>
          <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{p.input.description}</p>
          <p className="mt-2 font-mono text-[11px] text-subtle">
            {formatDate(p.created_at)}
            {showUser && <> · by <span className="font-medium text-foreground">{p.username}</span></>}
            {p.input.location && <> · {p.input.location}</>}
          </p>
          {p.notes && !editing && (
            <p className="mt-3 flex items-start gap-1.5 rounded-lg border border-border bg-elevated/50 p-2.5 text-sm text-foreground/90">
              <MessageSquare className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden /> {p.notes}
            </p>
          )}
        </div>
        {!editing && !confirmDelete && (
          <div className="flex shrink-0 flex-wrap gap-1 sm:flex-nowrap">
            <Button variant="ghost" size="sm" onClick={() => setShowDetails((v) => !v)} aria-expanded={showDetails}
              aria-label={`${showDetails ? "Hide" : "Show"} details for ${p.input.title}`}>
              <ChevronDown className={cn("size-4 transition-transform", showDetails && "rotate-180")} aria-hidden /> Details
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setEditing(true)} aria-label={`Edit feedback for ${p.input.title}`}>
              <Pencil className="size-4" aria-hidden /> Feedback
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setConfirmDelete(true)} aria-label={`Delete ${p.input.title}`}>
              <Trash2 className="size-4" aria-hidden />
            </Button>
          </div>
        )}
        {confirmDelete && (
          <div className="flex shrink-0 flex-wrap items-center gap-2 rounded-lg border border-fraud/30 bg-fraud/[0.06] px-3 py-2 text-sm" role="group" aria-label="Confirm deletion">
            <span className="text-[#ffc2ca]">Delete this prediction?</span>
            <Button variant="danger" size="sm" loading={busy === "delete"} onClick={remove}>Delete</Button>
            <Button variant="secondary" size="sm" onClick={() => setConfirmDelete(false)} disabled={busy === "delete"}>Cancel</Button>
          </div>
        )}
      </div>

      {editing && (
        <div className="mt-4 space-y-3 border-t border-border pt-4">
          <SelectField label="Was the model right? What is this posting really?" value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            options={[{ value: "", label: "No feedback" }, { value: "fraudulent", label: "Fraudulent" }, { value: "genuine", label: "Genuine" }]} />
          <TextAreaField label="Notes" rows={2} maxChars={LIMITS.notes} value={notes} onChange={(e) => setNotes(e.target.value)}
            placeholder="Optional, e.g. 'asked for bank details'" />
          <div className="flex gap-2">
            <Button size="sm" onClick={save} loading={busy === "save"}><Check className="size-4" aria-hidden /> Save</Button>
            <Button size="sm" variant="secondary" disabled={busy === "save"}
              onClick={() => { setEditing(false); setFeedback(p.feedback ?? ""); setNotes(p.notes ?? ""); setError(null); }}>
              <X className="size-4" aria-hidden /> Cancel
            </Button>
          </div>
        </div>
      )}
      {showDetails && <PredictionAnalysisView prediction={p} className="mt-4 border-t border-border pt-4" />}
      {error && <p role="alert" className="mt-3 text-sm text-fraud">{error}</p>}
    </Card>
  );
}
