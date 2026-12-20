// Next.js 16 Proxy (formerly Middleware): optimistic route protection (requirement A2).
// Private pages without a session cookie redirect to /login?next=...; logged-in users skip the
// login/register pages. The real check happens in FastAPI on every API call (an invalid or expired
// token returns 401 and the app redirects to /login).
import { NextResponse, type NextRequest } from "next/server";

import { redirectFor } from "@/lib/routes";

const SESSION_COOKIE = "fjd_session";

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const target = redirectFor(pathname, search, request.cookies.has(SESSION_COOKIE));
  return target ? NextResponse.redirect(new URL(target, request.url)) : NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/history/:path*", "/metrics/:path*", "/admin/:path*", "/login", "/register"],
};
