import { act, renderHook, waitFor } from "@testing-library/react";

import { useApi } from "@/hooks/useApi";
import { ApiError } from "@/lib/api";

describe("useApi", () => {
  it("goes from loading to data", async () => {
    const { result } = renderHook(() => useApi(() => Promise.resolve(42)));
    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.data).toBe(42);
    expect(result.current.error).toBeNull();
  });

  it("exposes errors and recovers on refetch", async () => {
    const fetcher = vi.fn().mockRejectedValueOnce(new ApiError(500, "boom", "Server error")).mockResolvedValueOnce("ok");
    const { result } = renderHook(() => useApi(fetcher));
    await waitFor(() => expect(result.current.error?.message).toBe("Server error"));
    let done: Promise<void> = Promise.resolve();
    act(() => {
      done = result.current.refetch();
    });
    expect(result.current.error).toBeNull(); // error clears as soon as the retry starts
    expect(result.current.loading).toBe(true);
    await act(() => done);                   // refetch() resolves once the new result is in
    expect(result.current.data).toBe("ok");
    expect(result.current.loading).toBe(false);
  });

  it("ignores a stale response that arrives after a newer one", async () => {
    const resolvers: Record<number, (v: string) => void> = {};
    const { result, rerender } = renderHook(({ page }) => useApi(() => new Promise<string>((r) => { resolvers[page] = r; }), [page]),
      { initialProps: { page: 1 } });
    rerender({ page: 2 });
    await act(async () => resolvers[2]("page 2"));
    await act(async () => resolvers[1]("page 1"));
    expect(result.current.data).toBe("page 2");
  });
});
