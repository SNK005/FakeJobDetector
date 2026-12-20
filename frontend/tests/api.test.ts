import { ApiError, api, request } from "@/lib/api";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

afterEach(() => vi.unstubAllGlobals());

describe("request", () => {
  it("parses the backend error body into an ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(422, {
      error: { code: "validation_error", message: "Invalid input.", details: [{ field: "body.title", message: "Field required" }] },
    })));
    const err = await request("/api/backend/predict").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 422, code: "validation_error", message: "Invalid input." });
    expect((err as ApiError).details[0].field).toBe("body.title");
  });

  it("signals an expired session on 401 (except for auth routes)", async () => {
    const listener = vi.fn();
    window.addEventListener("fjd:unauthorized", listener);
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json(401, { error: { code: "x", message: "y" } })));
    await expect(request("/api/backend/predictions")).rejects.toBeInstanceOf(ApiError);
    await expect(request("/api/auth/login")).rejects.toBeInstanceOf(ApiError);
    expect(listener).toHaveBeenCalledTimes(1);
    window.removeEventListener("fjd:unauthorized", listener);
  });

  it("turns a network failure into a friendly ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(request("/api/backend/metrics")).rejects.toMatchObject({ code: "network_error" });
  });

  it("returns undefined for 204 No Content", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(api.delete("predictions/abc")).resolves.toBeUndefined();
  });
});

describe("api.get", () => {
  it("builds the proxy URL and drops empty query parameters", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(200, { items: [] }));
    vi.stubGlobal("fetch", fetchMock);
    await api.get("predictions", { skip: 0, limit: 10, label: "", has_feedback: undefined, sort: "newest" });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/backend/predictions?skip=0&limit=10&sort=newest");
  });
});
