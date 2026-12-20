// POST /api/auth/login  { username, password }
// Exchanges the credentials for a JWT at FastAPI's OAuth2 /token endpoint and stores the token in an
// httpOnly cookie. The token itself is never sent to the browser's JavaScript.
import { cookies } from "next/headers";

import { SESSION_COOKIE, backendFetch, errorJson, sessionCookieOptions } from "@/lib/server/backend";

export async function POST(request: Request) {
  let body: { username?: unknown; password?: unknown };
  try {
    body = await request.json();
  } catch {
    return errorJson(400, "bad_request", "Invalid request body.");
  }
  if (typeof body.username !== "string" || typeof body.password !== "string" || !body.username || !body.password) {
    return errorJson(422, "validation_error", "Username and password are required.");
  }
  const res = await backendFetch("token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: body.username, password: body.password }),
  });
  if (!res.ok) return new Response(res.body, { status: res.status, headers: { "Content-Type": "application/json" } });

  const token = (await res.json()) as { access_token: string; expires_in: number; role: string; username: string };
  (await cookies()).set(SESSION_COOKIE, token.access_token, sessionCookieOptions(token.expires_in));
  return Response.json({ username: token.username, role: token.role, expires_in: token.expires_in });
}
