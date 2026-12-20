import { hasErrors, passwordChecks, validateLogin, validatePassword, validatePosting, validateRegister } from "@/lib/validation";

const posting = { title: "Engineer", description: "A long enough job description.", company_profile: "", requirements: "", benefits: "", salary_range: "" };

describe("validateRegister", () => {
  it("accepts valid input", () => {
    expect(validateRegister({ username: "alice_01", email: "alice@example.com", password: "Secret123", confirm: "Secret123" })).toEqual({});
  });

  it("reports every invalid field", () => {
    const e = validateRegister({ username: "a", email: "not-an-email", password: "short", confirm: "other" });
    expect(Object.keys(e).sort()).toEqual(["confirm", "email", "password", "username"]);
  });

  it("rejects a password that contains the username", () => {
    expect(validatePassword("Alice1234x", "alice")).toMatch(/username/);
    expect(passwordChecks("Alice1234x", "alice").find((c) => c.label.includes("username"))?.ok).toBe(false);
  });

  it("requires lowercase, uppercase and a digit", () => {
    expect(validatePassword("alllowercase1")).toMatch(/uppercase/);
    expect(validatePassword("ALLUPPERCASE1")).toMatch(/lowercase/);
    expect(validatePassword("NoDigitsHere")).toMatch(/digit/);
  });
});

describe("validateLogin", () => {
  it("requires both fields", () => {
    expect(hasErrors(validateLogin({ username: " ", password: "" }))).toBe(true);
    expect(validateLogin({ username: "bob", password: "x" })).toEqual({});
  });
});

describe("validatePosting", () => {
  it("accepts a minimal valid posting", () => {
    expect(validatePosting(posting)).toEqual({});
  });

  it("requires title and a full description", () => {
    const e = validatePosting({ ...posting, title: "  ", description: "too short" });
    expect(e.title).toBeDefined();
    expect(e.description).toMatch(/at least 20/);
  });

  it("enforces the backend length limits", () => {
    const e = validatePosting({ ...posting, title: "x".repeat(301), salary_range: "1".repeat(51) });
    expect(e.title).toMatch(/300/);
    expect(e.salary_range).toMatch(/50/);
  });
});
