// Landing page: Static Site Generation (rendered once at build time).
import { ArrowRight, BarChart3, Brain, BrainCircuit, Database, History, Lock, ScanSearch, ShieldCheck, TriangleAlert } from "lucide-react";
import Link from "next/link";

import { HeroBackdrop, HorizonGlow } from "@/components/decor/HeroBackdrop";
import { buttonVariants } from "@/components/ui/Button";
import { loadMetrics } from "@/lib/server/artifacts";
import { cn, int, pct } from "@/lib/utils";

export const dynamic = "force-static";

const FEATURES = [
  { icon: ScanSearch, title: "Instant analysis", text: "Paste a job posting and get a fraud probability in about a second." },
  { icon: Brain, title: "Built from 17,599 real postings", text: "A linear SVM over 55,599 text, category and numeric features." },
  { icon: History, title: "Your history and feedback", text: "Every prediction is saved to your account. Mark the model right or wrong." },
  { icon: BarChart3, title: "Transparent metrics", text: "Confusion matrix, ROC curve and precision/recall from a held-out test set." },
  { icon: Lock, title: "Secure by design", text: "JWT sessions in httpOnly cookies, Argon2 password hashing, role-based access." },
  { icon: Database, title: "Reproducible pipeline", text: "Gather, clean, split, engineer features and train, with leakage checks at every step." },
];

// The layers of every new analysis, as shown on the dashboard (kept deliberately separate).
const LAYERS = [
  { icon: BrainCircuit, tag: "ML model", tone: "accent", title: "Risk level and model evidence", text: "Low, uncertain or high risk from the model's probability, plus the features that pushed its score up or down." },
  { icon: TriangleAlert, tag: "Rules", tone: "warning", title: "Warning signs", text: "Hand-written checks for fee requests, bank details or messaging-app contact. Shown separately; not used by the model." },
  { icon: ShieldCheck, tag: "Guidance", tone: "metal", title: "Safety guidance", text: "Practical next steps chosen from the warning signs found and the risk level, with their sources." },
] as const;

const STEPS = [
  { n: 1, title: "Create a free account", text: "Register with a username, email and strong password." },
  { n: 2, title: "Paste a posting", text: "Title and description are enough; more fields improve accuracy." },
  { n: 3, title: "Read the verdict", text: "See the fraud probability, the decision threshold and the model's confidence." },
];

const TAG_TONES = {
  accent: "border-primary/30 bg-primary/10 text-primary",
  warning: "border-warning/30 bg-warning/10 text-warning",
  metal: "border-border-strong bg-elevated text-metal",
};

function SectionHeading({ eyebrow, title, text }: { eyebrow: string; title: string; text?: string }) {
  return (
    <div className="mx-auto max-w-2xl text-center">
      <p className="font-mono text-[11px] uppercase tracking-[0.24em] text-primary">[ {eyebrow} ]</p>
      <h2 className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h2>
      {text && <p className="mt-4 text-muted-foreground">{text}</p>}
    </div>
  );
}

export default async function HomePage() {
  const metrics = await loadMetrics();
  const m = metrics?.metrics;
  const stats = m
    ? [
        { label: "Test accuracy", value: pct(m.accuracy) },
        { label: "Fraud precision", value: pct(m.precision) },
        { label: "ROC AUC", value: m.roc_auc?.toFixed(3) ?? "–" },
        { label: "Test postings", value: int(m.n) },
      ]
    : [];

  return (
    <>
      {/* ---------- Hero ---------- */}
      <section className="relative -mt-px overflow-hidden">
        <HeroBackdrop />
        <div className="relative mx-auto max-w-5xl px-4 pb-28 pt-20 text-center sm:px-6 sm:pb-40 sm:pt-28">
          <span className="inline-flex items-center gap-2 rounded-full border border-primary/25 bg-primary/[0.06] px-3.5 py-1.5 text-xs font-medium text-primary backdrop-blur">
            <ShieldCheck className="size-3.5" aria-hidden /> AI-powered job-scam detection
          </span>
          <h1 className="mx-auto mt-8 max-w-4xl text-[2.6rem] font-semibold leading-[1.05] tracking-[-0.035em] sm:text-7xl">
            <span className="text-gradient-metal">Is that job offer</span>
            <br />
            <span className="text-gradient-lime">too good to be true?</span>
          </h1>
          <p className="mx-auto mt-7 max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
            FakeJob Detector checks a job posting for the patterns of employment scams and tells you how likely it is to be fraudulent, before you share your personal details.
          </p>
          <div className="mt-10 flex flex-col justify-center gap-3 sm:flex-row">
            <Link href="/register" className={buttonVariants({ size: "lg" })}>
              Get started free <ArrowRight className="size-4" aria-hidden />
            </Link>
            <Link href="/model" className={buttonVariants({ size: "lg", variant: "secondary" })}>
              How the model works
            </Link>
          </div>

          {stats.length > 0 && (
            <dl className="mx-auto mt-20 grid max-w-3xl grid-cols-2 overflow-hidden rounded-2xl border border-border bg-surface/70 shadow-[var(--shadow-panel)] backdrop-blur-md sm:grid-cols-4">
              {stats.map((s, i) => (
                <div key={s.label} className={cn("relative px-4 py-5 text-left sm:px-5",
                  i % 2 === 1 && "border-l border-border", i >= 2 && "border-t border-border sm:border-t-0", i === 2 && "sm:border-l")}>
                  <dt className="font-mono text-[10px] uppercase tracking-[0.18em] text-subtle">{s.label}</dt>
                  <dd className={cn("mt-2 font-display text-2xl font-semibold tabular-nums tracking-tight sm:text-[1.7rem]", i === 0 ? "text-primary" : "text-foreground")}>{s.value}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      </section>

      {/* ---------- Analysis layers ---------- */}
      <section className="relative mx-auto max-w-6xl px-4 py-24 sm:px-6">
        <SectionHeading eyebrow="Every analysis" title="Three layers, kept clearly apart"
          text="The model's verdict, the rule-based warning signs and the safety advice are shown separately, so you always know where each piece comes from." />
        <div className="mt-14 grid gap-5 md:grid-cols-3">
          {LAYERS.map(({ icon: Icon, tag, tone, title, text }, i) => (
            <div key={title} className={cn("group relative overflow-hidden rounded-2xl border border-border bg-gradient-to-b from-surface to-background p-6 transition-colors hover:border-border-strong",
              i === 0 && "md:shadow-[0_0_60px_-30px_rgba(185,255,57,0.5)]")}>
              <div aria-hidden className={cn("absolute inset-x-0 top-0 h-px", i === 0 ? "hairline-lime" : "bg-gradient-to-r from-transparent via-white/10 to-transparent")} />
              <div className="flex items-center justify-between">
                <span className={cn("grid size-11 place-items-center rounded-xl border", TAG_TONES[tone])}><Icon className="size-5" aria-hidden /></span>
                <span className={cn("rounded-full border px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.14em]", TAG_TONES[tone])}>{tag}</span>
              </div>
              <h3 className="mt-6 text-lg font-semibold">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ---------- Features ---------- */}
      <section className="relative mx-auto max-w-6xl px-4 pb-24 sm:px-6">
        <SectionHeading eyebrow="Platform" title="Everything you need to vet a posting"
          text="A complete machine-learning application, from raw data to a secure web interface." />
        <div className="mt-14 grid overflow-hidden rounded-2xl border border-border bg-border sm:grid-cols-2 lg:grid-cols-3" style={{ gap: 1 }}>
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <div key={title} className="group relative bg-background p-7 transition-colors hover:bg-surface">
              <Icon className="size-5 text-metal transition-colors group-hover:text-primary" aria-hidden />
              <h3 className="mt-5 font-semibold">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ---------- How it works ---------- */}
      <section className="relative border-y border-border/70 bg-surface/40">
        <div className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
          <SectionHeading eyebrow="Workflow" title="How it works" />
          <div className="relative mt-14">
          <div aria-hidden className="absolute left-[16.6%] right-[16.6%] top-6 hidden h-px bg-gradient-to-r from-primary/50 via-border-strong to-primary/50 md:block" />
          <ol className="relative grid gap-10 md:grid-cols-3 md:gap-6">
            {STEPS.map((s) => (
              <li key={s.n} className="relative flex flex-col items-center text-center">
                <span className="relative grid size-12 place-items-center rounded-full border border-primary/40 bg-background font-display text-lg font-semibold text-primary shadow-[0_0_30px_-6px_rgba(185,255,57,0.55)]">
                  {s.n}
                </span>
                <h3 className="mt-5 font-semibold">{s.title}</h3>
                <p className="mt-2 max-w-xs text-sm text-muted-foreground">{s.text}</p>
              </li>
            ))}
          </ol>
          </div>
        </div>
      </section>

      {/* ---------- Closing CTA ---------- */}
      <section className="relative overflow-hidden">
        <HorizonGlow />
        <div className="relative mx-auto max-w-4xl px-4 pb-28 pt-32 text-center sm:px-6 sm:pt-36">
          <h2 className="text-4xl font-semibold tracking-tight sm:text-5xl">
            <span className="text-gradient-metal">Check your first posting now</span>
          </h2>
          <p className="mt-4 text-muted-foreground">Free to use. Your predictions stay private to your account.</p>
          <div className="mt-10 flex flex-col justify-center gap-3 sm:flex-row">
            <Link href="/register" className={buttonVariants({ size: "lg" })}>Create account <ArrowRight className="size-4" aria-hidden /></Link>
            <Link href="/leaderboard" className={buttonVariants({ size: "lg", variant: "ghost" })}>Compare models</Link>
          </div>
        </div>
      </section>
    </>
  );
}
