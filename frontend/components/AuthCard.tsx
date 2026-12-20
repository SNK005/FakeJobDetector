import { Lock, ScanSearch, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

import { BrandMark } from "@/components/decor/BrandMark";
import { Card } from "@/components/ui/Card";

/** Centered card shell shared by the login and register pages, on a quiet orbital backdrop. */
export function AuthCard({ title, subtitle, children, footer }: { title: string; subtitle: string; children: ReactNode; footer: ReactNode }) {
  return (
    <div className="relative flex min-h-[calc(100vh-4rem)] items-center justify-center overflow-hidden px-4 py-14">
      {/* decorative backdrop: glowing ring + grid, kept well away from the form text */}
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="bg-grid mask-radial absolute inset-0 opacity-70" />
        <div className="absolute left-1/2 top-1/2 size-[640px] -translate-x-1/2 -translate-y-1/2 rounded-full border border-primary/10 sm:size-[760px]" />
        <div className="absolute left-1/2 top-1/2 size-[480px] -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/[0.04] sm:size-[560px]" />
        <div className="animate-pulse-soft absolute left-1/2 top-1/2 size-[640px] -translate-x-1/2 -translate-y-1/2 rounded-full sm:size-[760px]"
          style={{ background: "conic-gradient(from 200deg, transparent 0deg, rgba(185,255,57,0.35) 40deg, transparent 90deg, transparent 360deg)", mask: "radial-gradient(circle, transparent 69.6%, black 70%, black 70.4%, transparent 71%)" }} />
        <div className="absolute left-1/2 top-[18%] h-64 w-[36rem] -translate-x-1/2 rounded-full bg-primary/[0.08] blur-[100px]" />
      </div>

      <div className="relative w-full max-w-md">
        <div className="mb-8 text-center">
          <BrandMark className="mx-auto mb-5 size-12 rounded-xl [&>svg]:size-6" />
          <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-2 text-sm text-muted-foreground">{subtitle}</p>
        </div>
        <Card className="bg-card/90 p-6 sm:p-8">{children}</Card>
        <p className="mt-6 text-center text-sm text-muted-foreground">{footer}</p>
        <ul className="mt-8 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-xs text-subtle" aria-label="Security">
          <li className="flex items-center gap-1.5"><Lock className="size-3.5" aria-hidden /> httpOnly session cookie</li>
          <li className="flex items-center gap-1.5"><ShieldCheck className="size-3.5" aria-hidden /> Argon2 password hashing</li>
          <li className="flex items-center gap-1.5"><ScanSearch className="size-3.5" aria-hidden /> Private predictions</li>
        </ul>
      </div>
    </div>
  );
}
