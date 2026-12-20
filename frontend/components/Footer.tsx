import Link from "next/link";

import { BrandMark } from "@/components/decor/BrandMark";

const linkClass = "text-muted-foreground transition-colors hover:text-primary";

export function Footer() {
  return (
    <footer className="relative mt-16 border-t border-border/70 bg-background/80">
      <div aria-hidden className="hairline-lime absolute inset-x-0 -top-px mx-auto h-px max-w-3xl" />
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 text-sm sm:px-6 md:grid-cols-[1.4fr_1fr_1fr]">
        <div className="max-w-sm">
          <Link href="/" className="inline-flex items-center gap-2.5 font-display font-semibold">
            <BrandMark /> <span>FakeJob<span className="text-primary"> Detector</span></span>
          </Link>
          <p className="mt-4 text-muted-foreground">
            FakeJob Detector: Fake Job Posting Detection · Web Engineering &amp; AI semester project, Air University Islamabad
          </p>
        </div>
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-subtle">Explore</p>
          <ul className="mt-4 space-y-2.5">
            <li><Link href="/model" className={linkClass}>How it works</Link></li>
            <li><Link href="/leaderboard" className={linkClass}>Leaderboard</Link></li>
          </ul>
        </div>
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-subtle">Data</p>
          <ul className="mt-4 space-y-2.5">
            <li>
              <a href="https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction" target="_blank"
                rel="noopener noreferrer" className={linkClass}>Dataset</a>
            </li>
          </ul>
        </div>
      </div>
      <div className="border-t border-border/60">
        <p className="mx-auto max-w-7xl px-4 py-5 text-xs text-subtle sm:px-6">
          Predictions are statistical estimates, not guarantees. Always verify job offers independently.
        </p>
      </div>
    </footer>
  );
}
