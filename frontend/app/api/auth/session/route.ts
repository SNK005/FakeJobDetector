// GET /api/auth/session — the logged-in user (verified by FastAPI), or 401.
import { cookies } from "next/headers";

import { SESSION_COOKIE, backendFetch, errorJson } from "@/lib/server/backend";

export async function GET() {
  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  if (!token) return errorJson(401, "not_authenticated", "Not logged in.");
  const res = await backendFetch("users/me", { headers: { Authorization: `Bearer ${token}` } });
  if (res.status === 401) jar.delete(SESSION_COOKIE);              // expired or revoked: clear it
  return new Response(res.body, { status: res.status, headers: { "Content-Type": "application/json" } });
}
