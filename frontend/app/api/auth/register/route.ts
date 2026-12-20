// POST /api/auth/register  { username, email, password }
// Creates the account at FastAPI's /register, then logs the new user in (httpOnly cookie).
import { cookies } from "next/headers";

import { SESSION_COOKIE, backendFetch, errorJson, sessionCookieOptions } from "@/lib/server/backend";

export async function POST(request: Request) {
  let body: { username?: string; email?: string; password?: string };
  try {
    body = await request.json();
  } catch {
    return errorJson(400, "bad_request", "Invalid request body.");
  }
  const { username = "", email = "", password = "" } = body;
  const created = await backendFetch("register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, email, password }),
  });
  if (!created.ok) {
    return new Response(created.body, { status: created.status, headers: { "Content-Type": "application/json" } });
  }
  const login = await backendFetch("token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username, password }),
  });
  if (login.ok) {
    const token = (await login.json()) as { access_token: string; expires_in: number };
    (await cookies()).set(SESSION_COOKIE, token.access_token, sessionCookieOptions(token.expires_in));
  }
  return Response.json(await created.json(), { status: 201 });
}
