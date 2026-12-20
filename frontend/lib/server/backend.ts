// Server-only helpers used by the Next.js route handlers to reach FastAPI.
// Imported only from app/api/** route handlers (never from client components).

export const SESSION_COOKIE = "fjd_session";
export const BACKEND_URL = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");

/** Backend paths the browser may reach through /api/backend/... (no open proxy). */
const ALLOWED = [
  /^users\/me$/,
  /^predict$/,
  /^predictions(\/[A-Za-z0-9]+)?$/,
  /^metrics(\/history)?$/,
  /^pipeline\/(stages|gather\/validate|clean|features)$/,
  /^admin\/(users(\/[A-Za-z0-9]+)?|predictions|logs|model(\/reload)?)$/,
];

export function isAllowedBackendPath(path: string): boolean {
  return ALLOWED.some((re) => re.test(path));
}

export function errorJson(status: number, code: string, message: string): Response {
  return Response.json({ error: { code, message } }, { status });
}

export async function backendFetch(path: string, init: RequestInit = {}): Promise<Response> {
  try {
    return await fetch(`${BACKEND_URL}/${path}`, { ...init, cache: "no-store" });
  } catch {
    return errorJson(503, "backend_unavailable", "The API server is not reachable. Is the FastAPI backend running?");
  }
}

export function sessionCookieOptions(maxAgeSeconds: number) {
  return {
    httpOnly: true,                                   // not readable by JavaScript (XSS cannot steal it)
    secure: process.env.NODE_ENV === "production",    // HTTPS only in production
    sameSite: "lax" as const,                         // not sent on cross-site POSTs (CSRF)
    path: "/",
    maxAge: maxAgeSeconds,                            // same lifetime as the JWT
  };
}
