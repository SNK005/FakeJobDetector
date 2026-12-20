"use client";

// Admin panel (CSR, admin role only): users, the loaded model, and all users' predictions.
import { Cpu, RefreshCw, ScrollText, Search, Trash2, Users } from "lucide-react";
import { useState } from "react";

import { TextField } from "@/components/FormField";
import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { PredictionItem } from "@/components/PredictionItem";
import { RequireAuth } from "@/components/RequireAuth";
import { Alert, EmptyState, ErrorState, Skeleton } from "@/components/StateViews";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { useApi } from "@/hooks/useApi";
import { useAuth } from "@/hooks/useAuth";
import { ApiError, api } from "@/lib/api";
import type { Label, ModelInfo, Paginated, Prediction, User } from "@/lib/types";
import { cn, formatDate, int, modelLabel, num } from "@/lib/utils";

const errorText = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong.");

function ModelPanel() {
  const model = useApi(() => api.get<ModelInfo>("admin/model"));
  const [reloading, setReloading] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const reload = async () => {
    setReloading(true);
    setMessage(null);
    try {
      model.setData(await api.post<ModelInfo>("admin/model/reload"));
      setMessage({ tone: "success", text: "Model reloaded from the saved artifacts." });
    } catch (e) {
      setMessage({ tone: "error", text: errorText(e) });
    } finally {
      setReloading(false);
    }
  };

  const m = model.data;
  return (
    <Card>
      <CardHeader title="Loaded model" icon={<Cpu className="size-5" aria-hidden />}
        action={<Button size="sm" variant="secondary" onClick={reload} loading={reloading}>{!reloading && <RefreshCw className="size-4" aria-hidden />} Reload</Button>} />
      <CardBody className="space-y-4">
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
        {model.error ? (
          <ErrorState message={model.error.message} onRetry={model.refetch} />
        ) : model.loading || !m ? (
          <Skeleton className="h-24" />
        ) : !m.loaded ? (
          <Alert>Model not loaded{m.error ? `: ${m.error}` : "."} Predictions are unavailable until it is reloaded.</Alert>
        ) : (
          <>
            <p className="inline-flex items-center gap-2 rounded-full border border-primary/30 bg-primary/[0.07] px-3 py-1 text-xs font-medium text-primary" role="status">
              <span className="relative flex size-2" aria-hidden>
                <span className="absolute inset-0 animate-ping rounded-full bg-primary/60" />
                <span className="relative size-2 rounded-full bg-primary" />
              </span>
              Model loaded and serving predictions
            </p>
            <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border text-sm sm:grid-cols-3">
              {[["Model", modelLabel(m.model_name ?? ""), ""], ["Version", m.model_version, "break-all font-mono text-xs text-metal"],
                ["Threshold", num(m.threshold), "tabular-nums"], ["Features", int(m.n_features), "tabular-nums"],
                ["Training rows", int(m.trained_rows), "tabular-nums"], ["Loaded at", formatDate(m.loaded_at), ""]].map(([k, v, cls]) => (
                <div key={k} className="bg-card p-3.5">
                  <dt className="text-xs text-subtle">{k}</dt>
                  <dd className={cn("mt-1 font-medium text-foreground", cls)}>{v}</dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </CardBody>
    </Card>
  );
}

function UsersPanel() {
  const { user: me } = useAuth();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [skip, setSkip] = useState(0);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const users = useApi(() => api.get<Paginated<User>>("admin/users", { skip, limit: 10, search: query }), [skip, query]);

  const update = async (u: User, body: Partial<Pick<User, "role" | "is_active">>) => {
    setBusyId(u.id);
    setActionError(null);
    try {
      const updated = await api.put<User>(`admin/users/${u.id}`, body);
      users.setData((prev) => (prev ? { ...prev, items: prev.items.map((x) => (x.id === u.id ? updated : x)) } : prev));
    } catch (e) {
      setActionError(errorText(e));
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (u: User) => {
    if (!window.confirm(`Delete user "${u.username}" and all of their predictions?`)) return;
    setBusyId(u.id);
    setActionError(null);
    try {
      await api.delete(`admin/users/${u.id}?delete_predictions=true`);
      await users.refetch();
    } catch (e) {
      setActionError(errorText(e));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <Card>
      <CardHeader title="Users" icon={<Users className="size-5" aria-hidden />} iconTone="metal" description={users.data ? `${int(users.data.total)} accounts` : undefined} />
      <CardBody className="space-y-4">
        <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); setSkip(0); setQuery(search.trim()); }}>
          <TextField label="Search by username or email" value={search} onChange={(e) => setSearch(e.target.value)} wrapperClassName="flex-1" maxLength={100} />
          <Button type="submit" variant="secondary"><Search className="size-4" aria-hidden /> Search</Button>
        </form>
        {actionError && <Alert>{actionError}</Alert>}
        {users.error ? (
          <ErrorState message={users.error.message} onRetry={users.refetch} />
        ) : users.loading && !users.data ? (
          <Skeleton className="h-40" />
        ) : !users.data?.items.length ? (
          <EmptyState title="No users found" />
        ) : (
          <>
            <div className="overflow-x-auto rounded-lg border border-border bg-input/30">
              <table className="w-full text-sm">
                <thead className="bg-elevated/60 text-left font-mono text-[10.5px] uppercase tracking-[0.14em] text-subtle">
                  <tr>
                    <th scope="col" className="px-3 py-2">User</th>
                    <th scope="col" className="px-3 py-2">Role</th>
                    <th scope="col" className="px-3 py-2">Status</th>
                    <th scope="col" className="px-3 py-2">Joined</th>
                    <th scope="col" className="px-3 py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {users.data.items.map((u) => {
                    const self = u.id === me?.id;
                    return (
                      <tr key={u.id} className={cn("border-t border-border transition-colors hover:bg-elevated/40", busyId === u.id && "opacity-50")}>
                        <td className="px-3 py-2">
                          <p className="font-medium text-foreground">{u.username}{self && <span className="ml-1 text-xs text-muted-foreground">(you)</span>}</p>
                          <p className="text-xs text-muted-foreground">{u.email}</p>
                        </td>
                        <td className="px-3 py-2">
                          <select aria-label={`Role of ${u.username}`} value={u.role} disabled={self || busyId === u.id}
                            onChange={(e) => update(u, { role: e.target.value as User["role"] })}
                            className="rounded-md border border-border bg-input px-2 py-1 text-sm text-foreground hover:border-border-strong focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:opacity-60">
                            <option value="user">user</option>
                            <option value="admin">admin</option>
                          </select>
                        </td>
                        <td className="px-3 py-2">
                          <button type="button" disabled={self || busyId === u.id} onClick={() => update(u, { is_active: !u.is_active })}
                            aria-label={`${u.is_active ? "Deactivate" : "Activate"} ${u.username}`} className="disabled:cursor-not-allowed">
                            <Badge tone={u.is_active ? "genuine" : "neutral"}>{u.is_active ? "Active" : "Inactive"}</Badge>
                          </button>
                        </td>
                        <td className="whitespace-nowrap px-3 py-2 text-xs text-muted-foreground">{formatDate(u.created_at)}</td>
                        <td className="px-3 py-2 text-right">
                          <Button variant="ghost" size="sm" disabled={self || busyId === u.id} onClick={() => remove(u)} aria-label={`Delete ${u.username}`}>
                            <Trash2 className="size-4" aria-hidden />
                          </Button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <Pagination skip={skip} limit={10} total={users.data.total} onChange={setSkip} />
          </>
        )}
      </CardBody>
    </Card>
  );
}

function AllPredictionsPanel() {
  const [skip, setSkip] = useState(0);
  const preds = useApi(() => api.get<Paginated<Prediction>>("admin/predictions", { skip, limit: 5 }), [skip]);

  const save = async (id: string, feedback: Label | null, notes: string | null) => {
    const updated = await api.put<Prediction>(`predictions/${id}`, { feedback, notes });
    preds.setData((prev) => (prev ? { ...prev, items: prev.items.map((p) => (p.id === id ? updated : p)) } : prev));
  };
  const remove = async (id: string) => {
    await api.delete(`predictions/${id}`);
    await preds.refetch();
  };

  return (
    <Card>
      <CardHeader title="All prediction logs" icon={<ScrollText className="size-5" aria-hidden />} iconTone="metal" description={preds.data ? `${int(preds.data.total)} predictions from all users` : undefined} />
      <CardBody>
        {preds.error ? (
          <ErrorState message={preds.error.message} onRetry={preds.refetch} />
        ) : preds.loading && !preds.data ? (
          <Skeleton className="h-40" />
        ) : !preds.data?.items.length ? (
          <EmptyState title="No predictions yet" />
        ) : (
          <>
            <ul className="space-y-3">
              {preds.data.items.map((p) => (
                <li key={p.id}><PredictionItem prediction={p} onSave={save} onDelete={remove} showUser /></li>
              ))}
            </ul>
            <Pagination skip={skip} limit={5} total={preds.data.total} onChange={setSkip} />
          </>
        )}
      </CardBody>
    </Card>
  );
}

export default function AdminPage() {
  return (
    <RequireAuth role="admin">
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6">
        <PageHeader eyebrow="Administration" title="Admin panel" description="Manage users, the served model and all prediction logs." />
        <ModelPanel />
        <UsersPanel />
        <AllPredictionsPanel />
      </div>
    </RequireAuth>
  );
}
