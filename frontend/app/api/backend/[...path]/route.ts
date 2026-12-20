// /api/backend/<path> — authenticated proxy from the browser to FastAPI.
// Adds "Authorization: Bearer <JWT>" from the httpOnly cookie, so the token never reaches client
// JavaScript. Only an allow-list of backend paths can be reached (no open proxy).
import { cookies } from "next/headers";
import type { NextRequest } from "next/server";

import { SESSION_COOKIE, backendFetch, errorJson, isAllowedBackendPath } from "@/lib/server/backend";

async function forward(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const backendPath = path.map(encodeURIComponent).join("/");
  if (!isAllowedBackendPath(backendPath)) return errorJson(404, "not_found", "Unknown API route.");

  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  if (!token) return errorJson(401, "not_authenticated", "Not logged in.");

  const method = request.method;
  const hasBody = method === "POST" || method === "PUT";
  const res = await backendFetch(`${backendPath}${request.nextUrl.search}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, ...(hasBody ? { "Content-Type": "application/json" } : {}) },
    body: hasBody ? await request.text() : undefined,
  });
  if (res.status === 401) jar.delete(SESSION_COOKIE);
  if (res.status === 204) return new Response(null, { status: 204 });
  return new Response(res.body, {
    status: res.status,
    headers: { "Content-Type": res.headers.get("Content-Type") ?? "application/json" },
  });
}

export const GET = forward;
export const POST = forward;
export const PUT = forward;
export const DELETE = forward;
