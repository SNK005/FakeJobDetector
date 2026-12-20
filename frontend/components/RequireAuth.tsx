"use client";

// Second line of route protection (after proxy.ts): waits for the verified session and redirects
// to /login when there is none; optionally requires the admin role.
import { ShieldAlert } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { EmptyState, Loader } from "@/components/StateViews";
import { useAuth } from "@/hooks/useAuth";
import type { Role } from "@/lib/types";

export function RequireAuth({ children, role }: { children: ReactNode; role?: Role }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [loading, user, router, pathname]);

  if (loading || !user) return <Loader label="Checking your session…" />;
  if (role && user.role !== role) {
    return (
      <EmptyState icon={<ShieldAlert className="size-6" aria-hidden />} title="Access denied"
        description="This page is only available to administrators." />
    );
  }
  return <>{children}</>;
}
