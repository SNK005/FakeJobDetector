"use client";

// Auth context + custom hook. Holds the logged-in user (verified by FastAPI through
// /api/auth/session). The JWT stays in an httpOnly cookie and is never visible here.
import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiError, request } from "@/lib/api";
import type { User } from "@/lib/types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<User | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const me = await request<User>("/api/auth/session");
      setUser(me);
      return me;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  // Initial session check (state is only set in the promise callbacks).
  useEffect(() => {
    let active = true;
    request<User>("/api/auth/session")
      .then((me) => active && setUser(me), () => active && setUser(null))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  // Any API call that returns 401 (expired / revoked token) ends the session.
  useEffect(() => {
    const onUnauthorized = () => {
      setUser(null);
      const here = window.location.pathname + window.location.search;
      router.replace(`/login?next=${encodeURIComponent(here)}&expired=1`);
    };
    window.addEventListener("fjd:unauthorized", onUnauthorized);
    return () => window.removeEventListener("fjd:unauthorized", onUnauthorized);
  }, [router]);

  const login = useCallback(
    async (username: string, password: string) => {
      await request("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) });
      await refresh();
    },
    [refresh],
  );

  const register = useCallback(
    async (username: string, email: string, password: string) => {
      await request("/api/auth/register", { method: "POST", body: JSON.stringify({ username, email, password }) });
      await refresh();
    },
    [refresh],
  );

  const logout = useCallback(async () => {
    try {
      await request("/api/auth/logout", { method: "POST" });
    } catch (e) {
      if (!(e instanceof ApiError)) throw e;
    }
    setUser(null);
    router.replace("/login");
    router.refresh();
  }, [router]);

  const value = useMemo(() => ({ user, loading, login, register, logout, refresh }), [user, loading, login, register, logout, refresh]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
