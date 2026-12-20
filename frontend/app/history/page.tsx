"use client";

// Prediction history (CSR): filters, pagination, feedback editing and deletion.
import { History } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { PredictionItem } from "@/components/PredictionItem";
import { RequireAuth } from "@/components/RequireAuth";
import { SelectField } from "@/components/FormField";
import { EmptyState, ErrorState, Skeleton } from "@/components/StateViews";
import { buttonVariants } from "@/components/ui/Button";
import { useApi } from "@/hooks/useApi";
import { api } from "@/lib/api";
import type { Label, Paginated, Prediction } from "@/lib/types";

const LIMIT = 10;

function HistoryList() {
  const [label, setLabel] = useState("");
  const [feedback, setFeedback] = useState("");
  const [sort, setSort] = useState("newest");
  const [skip, setSkip] = useState(0);

  const { data, error, loading, refetch, setData } = useApi(
    () => api.get<Paginated<Prediction>>("predictions", { skip, limit: LIMIT, sort, label, has_feedback: feedback }),
    [skip, sort, label, feedback],
  );

  const changeFilter = (setter: (v: string) => void) => (e: { target: { value: string } }) => {
    setter(e.target.value);
    setSkip(0);
  };

  const save = async (id: string, fb: Label | null, notes: string | null) => {
    const updated = await api.put<Prediction>(`predictions/${id}`, { feedback: fb, notes });
    setData((prev) => (prev ? { ...prev, items: prev.items.map((p) => (p.id === id ? updated : p)) } : prev));
  };

  const remove = async (id: string) => {
    await api.delete(`predictions/${id}`);
    // Step back a page if the last item of a page was deleted, otherwise reload the current page.
    if (data && data.items.length === 1 && skip > 0) setSkip(Math.max(0, skip - LIMIT));
    else await refetch();
  };

  const filtered = label !== "" || feedback !== "";
  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <PageHeader eyebrow="History" title="Your predictions" description="Review past analyses, tell us whether the model was right, or delete entries." />

      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        <SelectField label="Prediction" value={label} onChange={changeFilter(setLabel)}
          options={[{ value: "", label: "All" }, { value: "fraudulent", label: "Fraudulent" }, { value: "genuine", label: "Genuine" }]} />
        <SelectField label="Feedback" value={feedback} onChange={changeFilter(setFeedback)}
          options={[{ value: "", label: "Any" }, { value: "true", label: "With feedback" }, { value: "false", label: "Without feedback" }]} />
        <SelectField label="Sort" value={sort} onChange={changeFilter(setSort)}
          options={[{ value: "newest", label: "Newest first" }, { value: "oldest", label: "Oldest first" }]} />
      </div>

      {error ? (
        <ErrorState message={error.message} onRetry={refetch} />
      ) : loading && !data ? (
        <div className="space-y-4">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-32" />)}</div>
      ) : !data || data.items.length === 0 ? (
        <EmptyState icon={<History className="size-6" aria-hidden />}
          title={filtered ? "No predictions match these filters" : "No predictions yet"}
          description={filtered ? "Try a different filter." : "Analyse a job posting on the dashboard and it will appear here."}
          action={!filtered && <Link href="/dashboard" className={buttonVariants()}>Go to dashboard</Link>} />
      ) : (
        <div className={loading ? "opacity-60 transition-opacity" : undefined} aria-busy={loading}>
          <ul className="space-y-4">
            {data.items.map((p) => (
              <li key={p.id}>
                <PredictionItem prediction={p} onSave={save} onDelete={remove} />
              </li>
            ))}
          </ul>
          <Pagination skip={skip} limit={LIMIT} total={data.total} onChange={setSkip} />
        </div>
      )}
    </div>
  );
}

export default function HistoryPage() {
  return (
    <RequireAuth>
      <HistoryList />
    </RequireAuth>
  );
}
