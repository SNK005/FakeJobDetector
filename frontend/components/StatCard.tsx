import type { ReactNode } from "react";

import { Card } from "@/components/ui/Card";
import { cn } from "@/lib/utils";

export function StatCard({ label, value, hint, icon, tone = "default" }: { label: string; value: ReactNode; hint?: ReactNode; icon?: ReactNode; tone?: "default" | "fraud" | "genuine" | "accent" }) {
  return (
    <Card className="overflow-hidden p-5">
      <span aria-hidden className={cn("absolute inset-y-4 left-0 w-0.5 rounded-full",
        tone === "fraud" ? "bg-fraud/70" : tone === "genuine" ? "bg-genuine/70" : tone === "accent" ? "bg-primary" : "bg-border-strong")} />
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wider text-subtle">{label}</p>
        {icon && <span className="text-subtle">{icon}</span>}
      </div>
      <p className={cn("mt-3 font-display text-3xl font-semibold tabular-nums tracking-tight text-foreground",
        tone === "fraud" && "text-fraud", tone === "genuine" && "text-genuine", tone === "accent" && "text-primary")}>{value}</p>
      {hint && <p className="mt-1.5 text-xs text-muted-foreground">{hint}</p>}
    </Card>
  );
}
