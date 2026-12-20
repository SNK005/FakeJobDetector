// Route protection rules shared by proxy.ts (server) and the tests.

export const PRIVATE_PREFIXES = ["/dashboard", "/history", "/metrics", "/admin"] as const;
export const AUTH_PAGES = ["/login", "/register"] as const;

const matches = (pathname: string, prefix: string) => pathname === prefix || pathname.startsWith(`${prefix}/`);

export const isPrivatePath = (pathname: string) => PRIVATE_PREFIXES.some((p) => matches(pathname, p));
export const isAuthPage = (pathname: string) => AUTH_PAGES.some((p) => matches(pathname, p));

/** Only same-site relative paths are allowed as a post-login destination (no open redirect). */
export function safeNext(next: string | null | undefined, fallback = "/dashboard"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return fallback;
  return isAuthPage(next) ? fallback : next;
}

/** Where proxy.ts should redirect, or null to continue. */
export function redirectFor(pathname: string, search: string, hasSession: boolean): string | null {
  if (isPrivatePath(pathname) && !hasSession) {
    return `/login?next=${encodeURIComponent(pathname + search)}`;
  }
  if (isAuthPage(pathname) && hasSession) return "/dashboard";
  return null;
}
