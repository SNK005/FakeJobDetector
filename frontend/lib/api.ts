// Browser-side API client. The browser never talks to FastAPI directly and never sees the JWT:
// it calls the Next.js route handlers under /api, which attach the token from the httpOnly cookie.

import type { ApiErrorBody } from "./types";

export class ApiError extends Error {
  status: number;
  code: string;
  details: { field: string; message: string }[];

  constructor(status: number, code: string, message: string, details: { field: string; message: string }[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export async function parseError(res: Response): Promise<ApiError> {
  let body: Partial<ApiErrorBody> | null = null;
  try {
    body = (await res.json()) as Partial<ApiErrorBody>;
  } catch {
    body = null;
  }
  const err = body?.error;
  return new ApiError(
    res.status,
    err?.code ?? "error",
    err?.message ?? (res.status >= 500 ? "The server is not responding. Please try again." : "Request failed."),
    err?.details ?? [],
  );
}

export async function request<T>(url: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: { ...(init.body ? { "Content-Type": "application/json" } : {}), ...init.headers },
      credentials: "same-origin",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, "network_error", "Network error. Check your connection and try again.");
  }
  if (res.status === 401 && typeof window !== "undefined" && !url.startsWith("/api/auth/")) {
    window.dispatchEvent(new Event("fjd:unauthorized"));          // session expired -> AuthProvider redirects
  }
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Calls the FastAPI backend through the authenticated Next.js proxy (/api/backend/...). */
export const api = {
  get: <T>(path: string, params?: Record<string, string | number | boolean | undefined | null>) => {
    const qs = new URLSearchParams();
    Object.entries(params ?? {}).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    const q = qs.toString();
    return request<T>(`/api/backend/${path}${q ? `?${q}` : ""}`);
  },
  post: <T>(path: string, body?: unknown) =>
    request<T>(`/api/backend/${path}`, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) => request<T>(`/api/backend/${path}`, { method: "PUT", body: JSON.stringify(body) }),
  delete: (path: string) => request<void>(`/api/backend/${path}`, { method: "DELETE" }),
};
