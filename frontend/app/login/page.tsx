import type { Metadata } from "next";
import { Suspense } from "react";

import { Loader } from "@/components/StateViews";

import { LoginForm } from "./LoginForm";

export const metadata: Metadata = { title: "Log in" };

// Client-side rendered form; Suspense is required because it reads the ?next= search parameter.
export default function LoginPage() {
  return (
    <Suspense fallback={<Loader />}>
      <LoginForm />
    </Suspense>
  );
}
