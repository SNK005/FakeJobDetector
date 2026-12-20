// Loading, empty and error states for every API call (requirement A1).
import { AlertTriangle, CheckCircle2, Inbox, Info, Loader2, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

export function Loader({ label = "Loading…", className }: { label?: string; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={cn("flex items-center justify-center gap-3 py-16 text-sm text-muted-foreground", className)}>
      <span className="relative grid size-8 place-items-center">
        <span className="absolute inset-0 rounded-full border border-primary/20" aria-hidden />
        <Loader2 className="size-5 animate-spin text-primary" aria-hidden />
      </span>
      {label}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div className={cn("relative overflow-hidden rounded-xl border border-border/60 bg-elevated/60", className)} aria-hidden>
      <div className="absolute inset-0 animate-pulse bg-gradient-to-r from-transparent via-white/[0.04] to-transparent" />
    </div>
  );
}

export function EmptyState({ title, description, action, icon }: { title: string; description?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="relative flex flex-col items-center justify-center gap-2 overflow-hidden rounded-xl border border-dashed border-border-strong bg-surface/50 px-6 py-14 text-center">
      <div aria-hidden className="absolute left-1/2 top-6 size-28 -translate-x-1/2 rounded-full bg-primary/[0.06] blur-2xl" />
      <div className="relative mb-2 grid size-12 place-items-center rounded-full border border-border-strong bg-elevated text-metal">
        {icon ?? <Inbox className="size-6" aria-hidden />}
      </div>
      <p className="relative font-display font-medium text-foreground">{title}</p>
      {description && <p className="relative max-w-sm text-sm text-muted-foreground">{description}</p>}
      {action && <div className="relative mt-3">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry, className }: { message: string; onRetry?: () => void; className?: string }) {
  return (
    <div role="alert" className={cn("flex flex-col items-center gap-3 rounded-xl border border-fraud/30 bg-fraud/[0.06] px-6 py-8 text-center", className)}>
      <span className="grid size-10 place-items-center rounded-full bg-fraud/10"><AlertTriangle className="size-5 text-fraud" aria-hidden /></span>
      <p className="text-sm text-[#ffc2ca]">{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RefreshCw className="size-4" aria-hidden /> Try again
        </Button>
      )}
    </div>
  );
}

export function Alert({ tone = "error", children }: { tone?: "error" | "success" | "info"; children: ReactNode }) {
  const styles = {
    error: "border-fraud/35 bg-fraud/[0.07] text-[#ffc2ca]",
    success: "border-genuine/30 bg-genuine/[0.07] text-[#b8f5d8]",
    info: "border-info/30 bg-info/[0.07] text-[#cfe1ff]",
  }[tone];
  const Icon = { error: AlertTriangle, success: CheckCircle2, info: Info }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cn("flex items-start gap-2.5 rounded-lg border px-4 py-3 text-sm", styles)}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}
