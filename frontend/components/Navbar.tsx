"use client";

import { BarChart3, History, LayoutDashboard, LogOut, Menu, ShieldHalf, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { BrandMark } from "@/components/decor/BrandMark";
import { buttonVariants } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/lib/utils";

const PUBLIC_LINKS = [
  { href: "/model", label: "How it works" },
  { href: "/leaderboard", label: "Leaderboard" },
];
const APP_LINKS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/history", label: "History", icon: History },
  { href: "/metrics", label: "Metrics", icon: BarChart3 },
];

export function Navbar() {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const links = [
    ...(user ? APP_LINKS : []),
    ...(user?.role === "admin" ? [{ href: "/admin", label: "Admin", icon: ShieldHalf }] : []),
    ...PUBLIC_LINKS.map((l) => ({ ...l, icon: undefined })),
  ];
  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);

  // Close the mobile menu with Escape.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header className="sticky top-0 z-40 border-b border-border/70 bg-background/70 backdrop-blur-xl supports-[backdrop-filter]:bg-background/55">
      <nav className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6" aria-label="Main">
        <Link href="/" className="group flex items-center gap-2.5 rounded-lg font-display font-semibold tracking-tight" onClick={() => setOpen(false)}>
          <BrandMark />
          <span className="hidden sm:inline">
            FakeJob<span className="text-primary"> Detector</span>
          </span>
        </Link>

        <div className="hidden items-center gap-0.5 rounded-full border border-border/80 bg-surface/60 p-1 lg:flex">
          {links.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} aria-current={isActive(href) ? "page" : undefined}
              className={cn("flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors",
                isActive(href)
                  ? "bg-primary/12 text-primary shadow-[inset_0_0_0_1px_rgba(185,255,57,0.3)]"
                  : "text-muted-foreground hover:bg-elevated hover:text-foreground")}>
              {Icon && <Icon className="hidden size-4 xl:block" aria-hidden />}
              {label}
            </Link>
          ))}
        </div>

        <div className="hidden items-center gap-2 lg:flex">
          {loading ? (
            <span className="h-8 w-28 animate-pulse rounded-lg bg-elevated" aria-hidden />
          ) : user ? (
            <>
              <span className="flex items-center gap-2 text-sm text-muted-foreground">
                <span className="grid size-7 place-items-center rounded-full border border-border-strong bg-elevated text-xs font-semibold uppercase text-foreground" aria-hidden>
                  {user.username.slice(0, 1)}
                </span>
                <span className="sr-only xl:hidden">Signed in as {user.username}</span>
                <span className="hidden max-w-36 truncate font-medium text-foreground xl:inline">{user.username}</span>
                {user.role === "admin" && <span className="rounded-full border border-primary/30 bg-primary/10 px-2 py-0.5 text-[11px] font-medium text-primary">admin</span>}
              </span>
              <button onClick={() => void logout()} className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <LogOut className="size-4" aria-hidden /> Log out
              </button>
            </>
          ) : (
            <>
              <Link href="/login" className={buttonVariants({ variant: "ghost", size: "sm" })}>Log in</Link>
              <Link href="/register" className={buttonVariants({ size: "sm" })}>Get started</Link>
            </>
          )}
        </div>

        <button className="rounded-lg border border-border p-2 text-muted-foreground hover:bg-elevated hover:text-foreground lg:hidden" onClick={() => setOpen((o) => !o)}
          aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} aria-controls="mobile-menu">
          {open ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </nav>

      {open && (
        <div id="mobile-menu" className="border-t border-border bg-background/95 px-4 py-3 backdrop-blur-xl lg:hidden">
          <div className="flex flex-col gap-1">
            {links.map(({ href, label, icon: Icon }) => (
              <Link key={href} href={href} onClick={() => setOpen(false)} aria-current={isActive(href) ? "page" : undefined}
                className={cn("flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-medium",
                  isActive(href) ? "bg-primary/10 text-primary" : "text-foreground hover:bg-elevated")}>
                {Icon && <Icon className="size-4" aria-hidden />}
                {label}
              </Link>
            ))}
            <div className="mt-2 border-t border-border pt-2">
              {user ? (
                <button onClick={() => { setOpen(false); void logout(); }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm font-medium hover:bg-elevated">
                  <LogOut className="size-4" aria-hidden /> Log out ({user.username})
                </button>
              ) : (
                <div className="flex gap-2">
                  <Link href="/login" onClick={() => setOpen(false)} className={cn(buttonVariants({ variant: "secondary", size: "sm" }), "flex-1")}>Log in</Link>
                  <Link href="/register" onClick={() => setOpen(false)} className={cn(buttonVariants({ size: "sm" }), "flex-1")}>Get started</Link>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
