// Confusion matrix as a 2x2 heat map (rows = actual, columns = predicted).
import type { ConfusionMatrix } from "@/lib/types";
import { cn, int } from "@/lib/utils";

export function ConfusionMatrixChart({ matrix }: { matrix: ConfusionMatrix }) {
  const { tn, fp, fn, tp } = matrix;
  const total = tn + fp + fn + tp || 1;
  const max = Math.max(tn, fp, fn, tp) || 1;
  const cells = [
    { key: "tn", label: "True negative", hint: "Genuine, predicted genuine", value: tn, correct: true },
    { key: "fp", label: "False positive", hint: "Genuine, flagged as fraud", value: fp, correct: false },
    { key: "fn", label: "False negative", hint: "Fraud, missed", value: fn, correct: false },
    { key: "tp", label: "True positive", hint: "Fraud, caught", value: tp, correct: true },
  ];

  return (
    <figure aria-label="Confusion matrix">
      <div className="grid grid-cols-[auto_1fr_1fr] gap-2 text-sm">
        <div />
        <div className="pb-1 text-center text-[11px] font-semibold uppercase tracking-wider text-subtle">Predicted genuine</div>
        <div className="pb-1 text-center text-[11px] font-semibold uppercase tracking-wider text-subtle">Predicted fraud</div>
        {[0, 1].map((row) => (
          <div key={row} className="contents">
            <div className="flex items-center pr-2 text-[11px] font-semibold uppercase tracking-wider text-subtle [writing-mode:vertical-rl] rotate-180 sm:[writing-mode:horizontal-tb] sm:rotate-0">
              {row === 0 ? "Actual genuine" : "Actual fraud"}
            </div>
            {cells.slice(row * 2, row * 2 + 2).map((c) => {
              const intensity = 0.12 + 0.78 * (c.value / max);
              return (
                <div key={c.key} data-testid={`cm-${c.key}`}
                  className={cn("flex min-h-28 flex-col items-center justify-center rounded-lg border p-3 text-center",
                    c.correct ? "border-primary/25" : "border-fraud/25",
                    c.correct && intensity > 0.55 ? "text-primary-foreground" : "text-foreground")}
                  style={{ backgroundColor: c.correct ? `rgba(185,255,57,${intensity * 0.9})` : `rgba(255,107,125,${0.08 + intensity * 0.5})` }}>
                  <span className="font-display text-2xl font-semibold tabular-nums">{int(c.value)}</span>
                  <span className="text-xs font-medium">{c.label}</span>
                  <span className="text-[11px] opacity-80">{((c.value / total) * 100).toFixed(1)}% · {c.hint}</span>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </figure>
  );
}
