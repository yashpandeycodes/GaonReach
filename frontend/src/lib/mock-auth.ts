/**
 * UI-only MOCK authentication handlers for `/login` and `/signup`.
 *
 * Security rules:
 * - Does NOT store plaintext passwords.
 * - Does NOT call Supabase or invent backend endpoints.
 * - Public signup ALWAYS creates a `citizen` account — never `administrator`
 *   or `emergency_responder`.
 *
 * Replace these handlers with Supabase Auth + `GET /api/v1/users/me` once
 * backend JWT verification is live.
 */

export interface MockAuthUser {
  fullName: string;
  email: string;
  role: "citizen";
  isMock: true;
}

export async function mockLogin(input: {
  email: string;
}): Promise<{ ok: true; user: MockAuthUser; message: string }> {
  await new Promise((resolve) => setTimeout(resolve, 300));
  const cleanEmail = input.email.trim().toLowerCase();
  const displayName = cleanEmail.split("@")[0] || "Demo User";

  return {
    ok: true,
    user: {
      fullName: displayName,
      email: cleanEmail,
      role: "citizen",
      isMock: true,
    },
    message:
      "Mock UI login only — no real authentication or session token was created.",
  };
}

export async function mockSignup(input: {
  fullName: string;
  email: string;
}): Promise<{ ok: true; user: MockAuthUser; message: string }> {
  await new Promise((resolve) => setTimeout(resolve, 350));
  const cleanEmail = input.email.trim().toLowerCase();

  return {
    ok: true,
    user: {
      fullName: input.fullName.trim(),
      email: cleanEmail,
      role: "citizen",
      isMock: true,
    },
    message:
      "Mock Citizen account preview created locally — no backend account was created.",
  };
}
