// POST /api/auth/logout — removes the session cookie.
import { cookies } from "next/headers";

import { SESSION_COOKIE } from "@/lib/server/backend";

export async function POST() {
  (await cookies()).delete(SESSION_COOKIE);
  return new Response(null, { status: 204 });
}
