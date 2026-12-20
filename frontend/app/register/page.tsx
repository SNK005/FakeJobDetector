import type { Metadata } from "next";
import { Suspense } from "react";

import { Loader } from "@/components/StateViews";

import { RegisterForm } from "./RegisterForm";

export const metadata: Metadata = { title: "Create account" };

export default function RegisterPage() {
  return (
    <Suspense fallback={<Loader />}>
      <RegisterForm />
    </Suspense>
  );
}
