// Client-side validation (requirement A1). The rules mirror the backend (backend/app/schemas.py),
// so users see clear messages before a request is sent. The backend still validates everything.

export type FieldErrors<T extends string = string> = Partial<Record<T, string>>;

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const USERNAME_RE = /^[A-Za-z0-9_.-]{3,30}$/;

export const LIMITS = { title: 300, longText: 20000, short: 300, salary: 50, notes: 2000 } as const;

export function validateEmail(email: string): string | undefined {
  if (!email.trim()) return "Email is required.";
  if (!EMAIL_RE.test(email.trim())) return "Enter a valid email address.";
  return undefined;
}

export function validateUsername(username: string): string | undefined {
  if (!username.trim()) return "Username is required.";
  if (!USERNAME_RE.test(username.trim()))
    return "3–30 characters: letters, digits, '_', '.' or '-'.";
  return undefined;
}

export interface PasswordCheck {
  label: string;
  ok: boolean;
}

export function passwordChecks(password: string, username = ""): PasswordCheck[] {
  return [
    { label: "At least 8 characters", ok: password.length >= 8 && password.length <= 128 },
    { label: "A lowercase letter", ok: /[a-z]/.test(password) },
    { label: "An uppercase letter", ok: /[A-Z]/.test(password) },
    { label: "A digit", ok: /\d/.test(password) },
    {
      label: "Does not contain the username",
      ok: !username.trim() || !password.toLowerCase().includes(username.trim().toLowerCase()),
    },
  ];
}

export function validatePassword(password: string, username = ""): string | undefined {
  if (!password) return "Password is required.";
  const failed = passwordChecks(password, username).find((c) => !c.ok);
  return failed ? `Password needs: ${failed.label.toLowerCase()}.` : undefined;
}

export type RegisterField = "username" | "email" | "password" | "confirm";

export function validateRegister(v: Record<RegisterField, string>): FieldErrors<RegisterField> {
  const errors: FieldErrors<RegisterField> = {
    username: validateUsername(v.username),
    email: validateEmail(v.email),
    password: validatePassword(v.password, v.username),
    confirm: !v.confirm ? "Please repeat the password." : v.confirm !== v.password ? "Passwords do not match." : undefined,
  };
  return clean(errors);
}

export type LoginField = "username" | "password";

export function validateLogin(v: Record<LoginField, string>): FieldErrors<LoginField> {
  return clean({
    username: v.username.trim() ? undefined : "Username or email is required.",
    password: v.password ? undefined : "Password is required.",
  });
}

export type PostingField = "title" | "description" | "company_profile" | "requirements" | "benefits" | "salary_range";

export function validatePosting(v: Record<PostingField, string>): FieldErrors<PostingField> {
  const tooLong = (s: string, max: number, name: string) =>
    s.length > max ? `${name} must be at most ${max.toLocaleString()} characters.` : undefined;
  return clean({
    title: !v.title.trim() ? "Job title is required." : tooLong(v.title, LIMITS.title, "Title"),
    description: !v.description.trim()
      ? "Job description is required."
      : v.description.trim().length < 20
        ? "Please paste the full description (at least 20 characters)."
        : tooLong(v.description, LIMITS.longText, "Description"),
    company_profile: tooLong(v.company_profile, LIMITS.longText, "Company profile"),
    requirements: tooLong(v.requirements, LIMITS.longText, "Requirements"),
    benefits: tooLong(v.benefits, LIMITS.longText, "Benefits"),
    salary_range: tooLong(v.salary_range, LIMITS.salary, "Salary range"),
  });
}

function clean<T extends string>(errors: FieldErrors<T>): FieldErrors<T> {
  return Object.fromEntries(Object.entries(errors).filter(([, v]) => v)) as FieldErrors<T>;
}

export function hasErrors(errors: object): boolean {
  return Object.keys(errors).length > 0;
}
