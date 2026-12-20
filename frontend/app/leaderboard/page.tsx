// Model leaderboard: Incremental Static Regeneration (regenerated at most once per hour), so a
// retrained model's cross-validation results appear without rebuilding the site.
import { Trophy } from "lucide-react";
import type { Metadata } from "next";

import { ChartCard } from "@/components/ChartCard";
import { MetricsBarChart } from "@/components/charts/MetricsBarChart";
import { PageHeader } from "@/components/PageHeader";
import { EmptyState } from "@/components/StateViews";
import { Badge } from "@/components/ui/Badge";
import { Card, CardHeader } from "@/components/ui/Card";
import { loadCvResults } from "@/lib/server/artifacts";
import { formatDate, int, modelLabel, num, pct } from "@/lib/utils";

export const revalidate = 3600;

// Short, distinct axis labels for the F1 chart (the table keeps the full model names).
const CHART_LABELS: Record<string, string> = {
  linear_svm_balanced: "Linear SVM",
  logreg_balanced_c10: "LogReg C=10",
  random_forest_balanced: "Random Forest",
  logreg_balanced_c1: "LogReg C=1",
  logreg_unweighted: "LogReg Unweighted",
};
const chartLabel = (name: string) => CHART_LABELS[name] ?? modelLabel(name).split(" (")[0];
export const metadata: Metadata = { title: "Model leaderboard", description: "Cross-validation comparison of the candidate fake job classifiers." };

export default async function LeaderboardPage() {
  const cv = await loadCvResults();
  if (!cv) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <PageHeader title="Model leaderboard" />
        <EmptyState title="No cross-validation results yet" description="Run the training pipeline (Phase 3) to populate this page." />
      </div>
    );
  }
  const rows = Object.entries(cv.models)
    .map(([name, model]) => ({ name, ...model }))
    .sort((a, b) => b.oof.f1 - a.oof.f1);

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <PageHeader eyebrow="Leaderboard" title="Candidate model comparison"
        description={<>Out-of-fold scores from {cv.cv_folds.length}-fold cross-validation on {int(cv.training_rows)} training postings (folds {cv.cv_folds.join(", ")}). Test fold {cv.held_out_fold_untouched} stayed untouched. Selection rule: {cv.selection_rule}.</>} />

      <Card className="overflow-hidden">
        <CardHeader title="Ranking by fraud-class F1" description={`Results from ${formatDate(cv.created_at)} · this page refreshes hourly (ISR)`} icon={<Trophy className="size-5" aria-hidden />} />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-elevated/60 text-left font-mono text-[10.5px] uppercase tracking-[0.14em] text-subtle">
              <tr>
                <th scope="col" className="px-4 py-3">#</th>
                <th scope="col" className="px-4 py-3">Model</th>
                <th scope="col" className="px-4 py-3 text-right">F1</th>
                <th scope="col" className="px-4 py-3 text-right">Precision</th>
                <th scope="col" className="px-4 py-3 text-right">Recall</th>
                <th scope="col" className="px-4 py-3 text-right">PR AUC</th>
                <th scope="col" className="px-4 py-3 text-right">ROC AUC</th>
                <th scope="col" className="px-4 py-3 text-right">Fold F1 (mean ± sd)</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.name} className="border-t border-border transition-colors hover:bg-elevated/40">
                  <td className="px-4 py-3"><span className={i === 0 ? "grid size-7 place-items-center rounded-full border border-primary/40 bg-primary/10 font-display text-sm font-semibold text-primary" : "grid size-7 place-items-center rounded-full border border-border bg-elevated font-display text-sm font-semibold tabular-nums text-metal"}>{i + 1}</span></td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-foreground">{modelLabel(r.name)}</span>
                      {r.name === cv.selected_model && <Badge tone="accent">Selected</Badge>}
                    </div>
                    <p className="text-xs text-muted-foreground">{r.description}</p>
                  </td>
                  <td className="px-4 py-3 text-right font-semibold tabular-nums">{num(r.oof.f1)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{pct(r.oof.precision)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{pct(r.oof.recall)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{num(r.oof.pr_auc)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{num(r.oof.roc_auc)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{num(r.fold_f1_mean)} ± {num(r.fold_f1_std)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <ChartCard className="mt-6" title="Out-of-fold fraud F1 by model" description="Higher is better · the selected model is highlighted">
        <MetricsBarChart data={rows.map((r) => ({ id: r.name, name: chartLabel(r.name), value: r.oof.f1 }))} highlightId={cv.selected_model} />
      </ChartCard>

      <Card className="mt-6 overflow-hidden">
        <CardHeader title="Cross-validation folds" description="Outlier bounds and preprocessing were refitted inside every fold." />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-elevated/60 text-left font-mono text-[10.5px] uppercase tracking-[0.14em] text-subtle">
              <tr>
                <th scope="col" className="px-4 py-3">Validation fold</th>
                <th scope="col" className="px-4 py-3 text-right">Fit rows</th>
                <th scope="col" className="px-4 py-3 text-right">Outliers removed</th>
                <th scope="col" className="px-4 py-3 text-right">Validation rows</th>
                <th scope="col" className="px-4 py-3 text-right">Validation fraud</th>
              </tr>
            </thead>
            <tbody>
              {cv.folds.map((f) => (
                <tr key={f.validation_fold} className="border-t border-border tabular-nums transition-colors hover:bg-elevated/40">
                  <td className="px-4 py-3">Fold {f.validation_fold}</td>
                  <td className="px-4 py-3 text-right">{int(f.fit_rows)}</td>
                  <td className="px-4 py-3 text-right">{int(f.outliers_removed)}</td>
                  <td className="px-4 py-3 text-right">{int(f.validation_rows)}</td>
                  <td className="px-4 py-3 text-right">{int(f.validation_fraud)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
