"use client";

// Custom hook: load data from the API with loading / error / refetch state (requirement 5.1).
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/lib/api";

export interface ApiState<T> {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
  refetch: () => Promise<void>;
  setData: (updater: T | null | ((prev: T | null) => T | null)) => void;
}

interface Settled<T> {
  key: string | null; // which request produced this result
  data: T | null;
  error: ApiError | null;
}

/**
 * Runs `fetcher` on mount and whenever `deps` change (deps must be simple values).
 * `loading` is true while the result for the current deps has not arrived yet; the previous data
 * stays visible meanwhile. A response from an older request is discarded, so fast filter changes
 * never show outdated data.
 */
export function useApi<T>(fetcher: () => Promise<T>, deps: readonly unknown[] = []): ApiState<T> {
  const [nonce, setNonce] = useState(0);
  const [state, setState] = useState<Settled<T>>({ key: null, data: null, error: null });
  const fetcherRef = useRef(fetcher);
  const waiters = useRef<(() => void)[]>([]);
  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  const key = `${JSON.stringify(deps)}#${nonce}`;

  useEffect(() => {
    let active = true;
    const mine = waiters.current.splice(0);
    const finish = () => mine.forEach((resolve) => resolve());
    fetcherRef.current().then(
      (data) => {
        if (active) setState({ key, data, error: null });
        finish();
      },
      (e: unknown) => {
        if (active)
          setState((s) => ({ key, data: s.data, error: e instanceof ApiError ? e : new ApiError(0, "error", "Something went wrong.") }));
        finish();
      },
    );
    return () => {
      active = false;
    };
  }, [key]);

  const refetch = useCallback(
    () =>
      new Promise<void>((resolve) => {
        waiters.current.push(resolve);
        setNonce((n) => n + 1);
      }),
    [],
  );

  const setData = useCallback((updater: T | null | ((prev: T | null) => T | null)) => {
    setState((s) => ({ ...s, data: typeof updater === "function" ? (updater as (p: T | null) => T | null)(s.data) : updater }));
  }, []);

  const loading = state.key !== key;
  return { data: state.data, error: loading ? null : state.error, loading, refetch, setData };
}
