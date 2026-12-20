import { ShieldCheck } from "lucide-react";

import { cn } from "@/lib/utils";

/** The product mark: a lime shield in a dark tile with a soft glow. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span className={cn("relative grid size-8 place-items-center rounded-lg border border-primary/40 bg-[#121a10] text-primary shadow-[0_0_24px_-6px_rgba(185,255,57,0.7)]", className)}>
      <ShieldCheck className="size-[18px]" aria-hidden />
    </span>
  );
}
