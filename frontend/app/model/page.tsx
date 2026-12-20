// Public model documentation: Static Site Generation from the saved Phase 3 artifacts.
import type { Metadata } from "next";

import { ChartCard } from "@/components/ChartCard";
import { ConfusionMatrixChart } from "@/components/charts/ConfusionMatrixChart";
import { MetricsBarChart } from "@/components/charts/MetricsBarChart";
import { RocCurveChart } from "@/components/charts/RocCurveChart";
import { PageHeader } from "@/components/PageHeader";
import { StatCard } from "@/components/StatCard";
import { EmptyState } from "@/components/StateViews";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { loadFeaturesReport, loadMetrics } from "@/lib/server/artifacts";
import { formatDate, int, modelLabel, num, pct } from "@/lib/utils";

export const dynamic = "force-static";
export const metadata: Metadata = { title: "Model documentation", description: "How the fake job posting classifier was built and how well it performs on held-out data." };

const PIPELINE = [
  { title: "Gather", text: "17,880 postings from the EMSCAD dataset (866 fraudulent, 4.8%), verified against a SHA-256 manifest." },
  { title: "Clean", text: "HTML and URLs stripped, whitespace normalised, 281 exact duplicates removed (17,599 rows left), missing values kept as an explicit signal." },
  { title: "Split", text: "5-fold group-aware split so that duplicate postings never cross folds. Fold 3 (19.99%) is the untouched test set." },
  { title: "Outliers", text: "IQR rule (k = 3.0) on salary bounds, fitted on training rows only and applied only to training rows." },
  { title: "Features", text: "TF-IDF word unigrams and bigrams of the text and title, one-hot categories, salary, counts and 15 binary flags." },
  { title: "Train and select", text: "5 candidate models compared by cross-validation on folds 0, 1, 2, 4; the threshold is tuned for fraud F1." },
];

export default async function ModelPage() {
  const [metrics, features] = await Promise.all([loadMetrics(), loadFeaturesReport()]);
  if (!metrics) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <PageHeader title="Model documentation" />
        <EmptyState title="Model artifacts not found" description="Run the training pipeline (Phase 3) and rebuild the frontend." />
      </div>
    );
  }
  const m = metrics.metrics;
  const bars = [
    { name: "Accuracy", value: m.accuracy },
    { name: "Precision", value: m.precision },
    { name: "Recall", value: m.recall },
    { name: "F1", value: m.f1 },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <PageHeader eyebrow="Model documentation" title={modelLabel(metrics.model_name)}
        description={<>Evaluated once on {int(metrics.test_set.rows)} held-out postings ({int(metrics.test_set.fraud)} fraudulent) that were never used for training, tuning or preprocessing. Version <code className="break-all rounded border border-border bg-elevated px-1.5 py-0.5 font-mono text-xs text-metal">{metrics.model_version}</code>, evaluated {formatDate(metrics.evaluated_at)}.</>} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Accuracy" value={pct(m.accuracy)} tone="accent" hint="All test postings classified correctly" />
        <StatCard label="Precision (fraud)" value={pct(m.precision)} hint="Flagged postings that really are fraudulent" />
        <StatCard label="Recall (fraud)" value={pct(m.recall)} hint="Fraudulent postings that get caught" tone="fraud" />
        <StatCard label="ROC AUC" value={num(m.roc_auc)} hint="Ranking quality across all thresholds" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <ChartCard title="Accuracy, precision, recall and F1" description={`Fraud class, at the tuned threshold ${num(metrics.threshold.value)}`}>
          <MetricsBarChart data={bars} highlightId="F1" />
        </ChartCard>
        <ChartCard title="Confusion matrix" description="Rows = actual class, columns = predicted class">
          <ConfusionMatrixChart matrix={m.confusion_matrix} />
        </ChartCard>
        <ChartCard title="ROC curve" description="True positive rate against false positive rate" className="lg:col-span-2"
          footer="The dashed diagonal is a random classifier (AUC 0.5). The closer the curve hugs the top-left corner, the better.">
          <RocCurveChart fpr={metrics.roc_curve.fpr} tpr={metrics.roc_curve.tpr} auc={metrics.roc_curve.auc} />
        </ChartCard>
      </div>

      <Card className="mt-6">
        <CardHeader title="How the model was built" description="Every fitted step uses training data only, so the test score is an honest estimate." />
        <CardBody>
          <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {PIPELINE.map((s, i) => (
              <li key={s.title} className="group relative rounded-lg border border-border bg-input/40 p-4 transition-colors hover:border-border-strong">
                <p className="font-mono text-[11px] font-medium uppercase tracking-[0.16em] text-primary">Step {String(i + 1).padStart(2, "0")}</p>
                <p className="mt-2 font-display font-semibold text-foreground">{s.title}</p>
                <p className="mt-1 text-sm text-muted-foreground">{s.text}</p>
              </li>
            ))}
          </ol>
        </CardBody>
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Training data" />
          <CardBody>
            <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border text-sm">
              <div className="bg-card p-3.5"><dt className="text-xs text-subtle">Rows fitted</dt><dd className="mt-1 font-display text-lg font-semibold tabular-nums">{int(metrics.train_set.rows_fitted)}</dd></div>
              <div className="bg-card p-3.5"><dt className="text-xs text-subtle">Outliers removed</dt><dd className="mt-1 font-display text-lg font-semibold tabular-nums">{int(metrics.train_set.outliers_removed)}</dd></div>
              <div className="bg-card p-3.5"><dt className="text-xs text-subtle">Features</dt><dd className="mt-1 font-display text-lg font-semibold tabular-nums">{int(features?.features.n_features)}</dd></div>
              <div className="bg-card p-3.5"><dt className="text-xs text-subtle">Decision threshold</dt><dd className="mt-1 font-display text-lg font-semibold tabular-nums">{num(metrics.threshold.value)}</dd></div>
            </dl>
            <p className="mt-4 text-xs text-muted-foreground">Threshold chosen by: {metrics.threshold.chosen_by}.</p>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Limitations" />
          <CardBody>
            <ul className="list-disc space-y-2 pl-5 text-sm text-muted-foreground">
              <li>About {pct(m.recall, 0)} of scams are caught; the rest look like genuine postings to the model. Treat a &quot;genuine&quot; verdict as &quot;no red flags found&quot;, not as proof.</li>
              <li>The data comes from 2012–2014 English-language postings, mostly from the US. Newer scam styles may be missed.</li>
              <li>Probabilities come from a sigmoid-calibrated SVM but remain estimates.</li>
            </ul>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
