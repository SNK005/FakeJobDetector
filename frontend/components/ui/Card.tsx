import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Dark layered panel with a hairline border and a faint top highlight. */
export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "relative rounded-xl border border-border bg-card/85 shadow-[var(--shadow-panel)] backdrop-blur-sm",
        "before:pointer-events-none before:absolute before:inset-x-6 before:top-0 before:h-px before:bg-gradient-to-r before:from-transparent before:via-white/10 before:to-transparent",
        className,
      )}
      {...props}
    />
  );
}

interface CardHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  icon?: ReactNode;
  className?: string;
  /** Colour of the icon chip; lime by default. */
  iconTone?: "accent" | "warning" | "metal";
}

const ICON_TONES = {
  accent: "border-primary/25 bg-primary/10 text-primary",
  warning: "border-warning/30 bg-warning/10 text-warning",
  metal: "border-border-strong bg-elevated text-metal",
};

export function CardHeader({ title, description, action, icon, className, iconTone = "accent" }: CardHeaderProps) {
  return (
    <div className={cn("flex flex-wrap items-start justify-between gap-x-4 gap-y-3 border-b border-border/80 px-5 py-4", className)}>
      <div className="flex min-w-0 items-start gap-3">
        {icon && <span className={cn("grid size-9 shrink-0 place-items-center rounded-lg border", ICON_TONES[iconTone])}>{icon}</span>}
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-foreground">{title}</h2>
          {description && <p className="mt-0.5 text-sm text-muted-foreground">{description}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-5", className)} {...props} />;
}
