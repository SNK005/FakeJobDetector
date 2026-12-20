"use client";

// Dashboard: Client-Side Rendering. Prediction form -> protected POST /predict, latest result,
// headline counts and the most recent predictions.
import { AlertTriangle, CheckCircle2, ClipboardList, MessageSquareText, ScanSearch } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PredictionAnalysisView } from "@/components/analysis/PredictionAnalysisView";
import { PageHeader } from "@/components/PageHeader";
import { PredictionForm } from "@/components/PredictionForm";
import { PredictionResultCard } from "@/components/PredictionResultCard";
import { RequireAuth } from "@/components/RequireAuth";
import { StatCard } from "@/components/StatCard";
import { Alert, EmptyState, ErrorState, Skeleton } from "@/components/StateViews";
import { Badge } from "@/components/ui/Badge";
import { buttonVariants } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { useApi } from "@/hooks/useApi";
import { useAuth } from "@/hooks/useAuth";
import { ApiError, api } from "@/lib/api";
import type { JobPostingInput, Paginated, Prediction } from "@/lib/types";
import { formatDate, int, pct } from "@/lib/utils";

interface Summary {
  total: number;
  fraud: number;
  feedback: number;
  recent: Prediction[];
}

async function loadSummary(): Promise<Summary> {
  const [all, fraud, feedback] = await Promise.all([
    api.get<Paginated<Prediction>>("predictions", { limit: 5, sort: "newest" }),
    api.get<Paginated<Prediction>>("predictions", { limit: 1, label: "fraudulent" }),
    api.get<Paginated<Prediction>>("predictions", { limit: 1, has_feedback: true }),
  ]);
  return { total: all.total, fraud: fraud.total, feedback: feedback.total, recent: all.items };
}

function Dashboard() {
  const { user } = useAuth();
  const summary = useApi(loadSummary);
  const [latest, setLatest] = useState<Prediction | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const analyse = async (payload: JobPostingInput) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const prediction = await api.post<Prediction>("predict", payload);
      setLatest(prediction);
      void summary.refetch();
      requestAnimationFrame(() => document.getElementById("result")?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
    } catch (e) {
      setSubmitError(e instanceof ApiError ? e.message : "Prediction failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const s = summary.data;
  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <PageHeader eyebrow="Dashboard" title={`Hello, ${user?.username ?? ""}`} description="Paste a job posting to check it for signs of fraud." />

      {summary.error ? (
        <ErrorState className="mb-6" message={summary.error.message} onRetry={summary.refetch} />
      ) : (
        <div className="mb-8 grid gap-4 sm:grid-cols-3">
          {summary.loading && !s ? (
            [0, 1, 2].map((i) => <Skeleton key={i} className="h-28" />)
          ) : (
            <>
              <StatCard label="Postings analysed" tone="accent" value={int(s?.total)} icon={<ClipboardList className="size-4" aria-hidden />} />
              <StatCard label="Flagged as fraudulent" value={int(s?.fraud)} tone="fraud" icon={<AlertTriangle className="size-4" aria-hidden />}
                hint={s && s.total > 0 ? `${pct(s.fraud / s.total)} of your checks` : undefined} />
              <StatCard label="Feedback given" value={int(s?.feedback)} icon={<MessageSquareText className="size-4" aria-hidden />}
                hint="Helps evaluate the model on real postings" />
            </>
          )}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="min-w-0 lg:col-span-3">
          <CardHeader title="Analyse a job posting" description="Title and description are required." icon={<ScanSearch className="size-5" aria-hidden />} />
          <CardBody>
            {submitError && <div className="mb-4"><Alert>{submitError}</Alert></div>}
            <PredictionForm onSubmit={analyse} submitting={submitting} />
          </CardBody>
        </Card>

        <div className="min-w-0 space-y-6 lg:col-span-2">
          <div id="result">
            {latest ? (
              <PredictionResultCard result={latest.result} title={latest.input.title} />
            ) : (
              <EmptyState icon={<ScanSearch className="size-6" aria-hidden />} title="No analysis yet"
                description="Your result will appear here, with the fraud probability and the model's confidence." />
            )}
          </div>

          <Card>
            <CardHeader title="Recent predictions" action={<Link href="/history" className={buttonVariants({ variant: "ghost", size: "sm" })}>View all</Link>} />
            <CardBody className="p-0">
              {summary.loading && !s ? (
                <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-12" />)}</div>
              ) : summary.error ? (
                <p className="p-5 text-sm text-muted-foreground">Could not load recent predictions.</p>
              ) : !s?.recent.length ? (
                <p className="p-5 text-sm text-muted-foreground">Nothing here yet. Analyse your first posting.</p>
              ) : (
                <ul className="divide-y divide-border">
                  {s.recent.map((p) => (
                    <li key={p.id} className="flex items-center gap-3 px-5 py-3 transition-colors hover:bg-elevated/40">
                      {p.result.is_fraudulent
                        ? <AlertTriangle className="size-4 shrink-0 text-fraud" aria-label="Fraudulent" />
                        : <CheckCircle2 className="size-4 shrink-0 text-genuine" aria-label="Genuine" />}
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{p.input.title}</p>
                        <p className="text-xs text-muted-foreground">{formatDate(p.created_at)}</p>
                      </div>
                      <Badge tone={p.result.is_fraudulent ? "fraud" : "genuine"}>{pct(p.result.fraud_probability, 0)}</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </CardBody>
          </Card>
        </div>
      </div>

      {latest && (
        <section aria-labelledby="analysis-heading" className="mt-12">
          <div className="mb-5 flex flex-col gap-3 border-b border-border pb-5 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="mb-2 font-mono text-[11px] uppercase tracking-[0.2em] text-primary">Analysis report</p>
              <h2 id="analysis-heading" className="text-2xl font-semibold">Detailed analysis</h2>
              <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
                The risk level and model evidence come from the trained model. Warning signs come from separate hand-written rules and are not used by the model.
              </p>
            </div>
            <ul className="flex shrink-0 flex-wrap gap-2 text-xs" aria-label="Legend">
              <li className="flex items-center gap-1.5 rounded-full border border-primary/30 bg-primary/[0.07] px-2.5 py-1 text-primary"><span className="size-1.5 rounded-full bg-primary" aria-hidden /> ML model</li>
              <li className="flex items-center gap-1.5 rounded-full border border-warning/30 bg-warning/[0.07] px-2.5 py-1 text-warning"><span className="size-1.5 rounded-full bg-warning" aria-hidden /> Hand-written rules</li>
            </ul>
          </div>
          <PredictionAnalysisView prediction={latest} />
        </section>
      )}
    </div>
  );
}

export default function DashboardPage() {
  return (
    <RequireAuth>
      <Dashboard />
    </RequireAuth>
  );
}
