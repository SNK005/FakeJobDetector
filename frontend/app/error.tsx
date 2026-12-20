"use client";

import { ErrorState } from "@/components/StateViews";

export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="mx-auto max-w-xl px-4 py-24">
      <ErrorState message="Something went wrong while showing this page." onRetry={reset} />
    </div>
  );
}
