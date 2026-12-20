import Link from "next/link";

import { buttonVariants } from "@/components/ui/Button";

export default function NotFound() {
  return (
    <div className="relative mx-auto flex max-w-xl flex-col items-center px-4 py-28 text-center">
      <div aria-hidden className="absolute left-1/2 top-16 size-56 -translate-x-1/2 rounded-full border border-primary/15 shadow-[0_0_80px_-20px_rgba(185,255,57,0.4)]" />
      <p className="relative font-display text-6xl font-semibold tracking-tight text-gradient-lime">404</p>
      <h1 className="relative mt-4 text-3xl font-semibold tracking-tight">Page not found</h1>
      <p className="relative mt-3 text-muted-foreground">The page you are looking for does not exist or has moved.</p>
      <Link href="/" className={buttonVariants({ className: "relative mt-8" })}>Back to home</Link>
    </div>
  );
}
