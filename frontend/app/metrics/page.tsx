"use client";

// Metrics (CSR): all charts come from the secure GET /metrics API of the running backend.
import { Gauge } from "lucide-react";

import { ChartCard } from "@/components/ChartCard";
import { ConfusionMatrixChart } from "@/components/charts/ConfusionMatrixChart";
import { MetricsBarChart } from "@/components/charts/MetricsBarChart";
import { RocCurveChart } from "@/components/charts/RocCurveChart";
import { PageHeader } from "@/components/PageHeader";
import { RequireAuth } from "@/components/RequireAuth";
import { StatCard } from "@/components/StatCard";
import { EmptyState, ErrorState, Skeleton } from "@/components/StateViews";
import { Badge } from "@/components/ui/Badge";
import { Card, CardHeader } from "@/components/ui/Card";
import { useApi } from "@/hooks/useApi";
import { api } from "@/lib/api";
import type { MetricsDocument, MetricsHistoryItem } from "@/lib/types";
import { formatDate, int, modelLabel, num, pct } from "@/lib/utils";

function MetricsView() {
  const metrics = useApi(() => api.get<MetricsDocument>("metrics"));
  const history = useApi(() => api.get<MetricsHistoryItem[]>("metrics/history"));

  if (metrics.error) {
    return metrics.error.status === 404
      ? <EmptyState icon={<Gauge className="size-6" aria-hidden />} title="No metrics stored yet" description="An administrator needs to load the model first." />
      : <ErrorState message={metrics.error.message} onRetry={metrics.refetch} />;
  }
  if (metrics.loading || !metrics.data) {
    return (
      <div className="space-y-6" aria-busy>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}</div>
        <div className="grid gap-6 lg:grid-cols-2"><Skeleton className="h-96" /><Skeleton className="h-96" /></div>
      </div>
    );
  }

  const d = metrics.data;
  const m = d.metrics;
  const bars = [
    { name: "Accuracy", value: m.accuracy },
    { name: "Precision", value: m.precision },
    { name: "Recall", value: m.recall },
    { name: "F1", value: m.f1 },
  ];
  return (
    <>
      <p className="mb-6 flex flex-wrap items-center gap-x-1 gap-y-2 rounded-xl border border-border bg-surface/60 px-4 py-3 text-sm text-muted-foreground">
        <span className="mr-1 inline-flex items-center gap-1.5 rounded-full border border-primary/30 bg-primary/[0.07] px-2 py-0.5 text-xs font-medium text-primary"><span className="size-1.5 rounded-full bg-primary" aria-hidden />Live</span>
        <span className="font-medium text-foreground">{modelLabel(d.model_name)}</span> · version <code className="break-all rounded border border-border bg-elevated px-1.5 py-0.5 font-mono text-xs text-metal">{d.model_version}</code> · evaluated {formatDate(d.evaluated_at)} on {int(d.test_set.rows)} held-out postings (fold {d.test_set.fold})
      </p>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Accuracy" value={pct(m.accuracy)} tone="accent" />
        <StatCard label="Precision (fraud)" value={pct(m.precision)} />
        <StatCard label="Recall (fraud)" value={pct(m.recall)} tone="fraud" />
        <StatCard label="F1 (fraud)" value={num(m.f1)} hint={`ROC AUC ${num(m.roc_auc)} · PR AUC ${num(m.pr_auc)}`} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <ChartCard title="Accuracy / Precision / Recall / F1" description={`Fraud class at threshold ${num(d.threshold.value)}`}
          footer={`At the default threshold 0.5: precision ${pct(d.metrics_at_0_5.precision)}, recall ${pct(d.metrics_at_0_5.recall)}, F1 ${num(d.metrics_at_0_5.f1)}.`}>
          <MetricsBarChart data={bars} highlightId="F1" />
        </ChartCard>
        <ChartCard title="Confusion matrix" description="Rows = actual, columns = predicted">
          <ConfusionMatrixChart matrix={m.confusion_matrix} />
        </ChartCard>
        <ChartCard title="ROC curve" description="Trade-off between catching fraud and false alarms" className="lg:col-span-2">
          <RocCurveChart fpr={d.roc_curve.fpr} tpr={d.roc_curve.tpr} auc={d.roc_curve.auc} />
        </ChartCard>
      </div>

      <Card className="mt-6 overflow-hidden">
        <CardHeader title="Cross-validation summary" description="Out-of-fold results on the training folds, used to choose the model" />
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-elevated/60 text-left font-mono text-[10.5px] uppercase tracking-[0.14em] text-subtle">
              <tr>
                <th scope="col" className="px-4 py-3">Model</th>
                <th scope="col" className="px-4 py-3 text-right">F1</th>
                <th scope="col" className="px-4 py-3 text-right">Precision</th>
                <th scope="col" className="px-4 py-3 text-right">Recall</th>
                <th scope="col" className="px-4 py-3 text-right">ROC AUC</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(d.cv_summary).sort(([, a], [, b]) => b.oof_f1 - a.oof_f1).map(([name, s]) => (
                <tr key={name} className="border-t border-border tabular-nums transition-colors hover:bg-elevated/40">
                  <td className="px-4 py-3">
                    {modelLabel(name)} {name === d.model_name && <Badge tone="accent" className="ml-1">Active</Badge>}
                  </td>
                  <td className="px-4 py-3 text-right font-semibold">{num(s.oof_f1)}</td>
                  <td className="px-4 py-3 text-right">{pct(s.oof_precision)}</td>
                  <td className="px-4 py-3 text-right">{pct(s.oof_recall)}</td>
                  <td className="px-4 py-3 text-right">{num(s.oof_roc_auc)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="mt-6 overflow-hidden">
        <CardHeader title="Model versions" description="Every model version stored in the database" />
        {history.error ? (
          <ErrorState className="m-5" message={history.error.message} onRetry={history.refetch} />
        ) : history.loading ? (
          <div className="p-5"><Skeleton className="h-16" /></div>
        ) : !history.data?.length ? (
          <p className="p-5 text-sm text-muted-foreground">No stored versions.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-elevated/60 text-left font-mono text-[10.5px] uppercase tracking-[0.14em] text-subtle">
                <tr>
                  <th scope="col" className="px-4 py-3">Version</th>
                  <th scope="col" className="px-4 py-3">Evaluated</th>
                  <th scope="col" className="px-4 py-3 text-right">Accuracy</th>
                  <th scope="col" className="px-4 py-3 text-right">F1</th>
                  <th scope="col" className="px-4 py-3 text-right">ROC AUC</th>
                </tr>
              </thead>
              <tbody>
                {history.data.map((h) => (
                  <tr key={h.model_version} className="border-t border-border tabular-nums transition-colors hover:bg-elevated/40">
                    <td className="px-4 py-3 font-mono text-xs">{h.model_version}</td>
                    <td className="px-4 py-3">{formatDate(h.evaluated_at)}</td>
                    <td className="px-4 py-3 text-right">{pct(h.accuracy)}</td>
                    <td className="px-4 py-3 text-right">{num(h.f1)}</td>
                    <td className="px-4 py-3 text-right">{num(h.roc_auc)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}

export default function MetricsPage() {
  return (
    <RequireAuth>
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <PageHeader eyebrow="Metrics" title="Model performance" description="Live from the secure metrics API: results on the held-out test set that the model never saw during training." />
        <MetricsView />
      </div>
    </RequireAuth>
  );
}
