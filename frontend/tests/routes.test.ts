import { isPrivatePath, redirectFor, safeNext } from "@/lib/routes";

describe("redirectFor (proxy.ts route protection)", () => {
  it("sends logged-out users from private pages to login, keeping the destination", () => {
    expect(redirectFor("/history", "?page=2", false)).toBe(`/login?next=${encodeURIComponent("/history?page=2")}`);
    expect(redirectFor("/admin", "", false)).toBe("/login?next=%2Fadmin");
  });

  it("lets logged-in users through and keeps public pages public", () => {
    expect(redirectFor("/dashboard", "", true)).toBeNull();
    expect(redirectFor("/", "", false)).toBeNull();
    expect(redirectFor("/model", "", false)).toBeNull();
    expect(redirectFor("/leaderboard", "", false)).toBeNull();
  });

  it("sends logged-in users away from login and register", () => {
    expect(redirectFor("/login", "", true)).toBe("/dashboard");
    expect(redirectFor("/register", "", true)).toBe("/dashboard");
  });

  it("matches whole path segments only", () => {
    expect(isPrivatePath("/metrics")).toBe(true);
    expect(isPrivatePath("/metrics/x")).toBe(true);
    expect(isPrivatePath("/metricsfoo")).toBe(false);
  });
});

describe("safeNext (no open redirects)", () => {
  it.each([
    [null, "/dashboard"],
    ["https://evil.example", "/dashboard"],
    ["//evil.example", "/dashboard"],
    ["/\\evil.example", "/dashboard"],
    ["/login", "/dashboard"],
    ["/history?label=fraudulent", "/history?label=fraudulent"],
  ])("safeNext(%s) -> %s", (input, expected) => {
    expect(safeNext(input)).toBe(expected);
  });
});
