import { cva, type VariantProps } from "class-variance-authority";
import type { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset", {
  variants: {
    tone: {
      neutral: "bg-elevated text-metal ring-border-strong",
      fraud: "bg-fraud/10 text-fraud ring-fraud/35",
      genuine: "bg-genuine/10 text-genuine ring-genuine/30",
      info: "bg-info/10 text-info ring-info/30",
      warning: "bg-warning/10 text-warning ring-warning/35",
      accent: "bg-primary/10 text-primary ring-primary/35",
    },
  },
  defaultVariants: { tone: "neutral" },
});

export function Badge({ className, tone, ...props }: HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}
