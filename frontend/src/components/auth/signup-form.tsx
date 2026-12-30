"use client";

import { useState } from "react";
import Link from "next/link";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Loader2 } from "lucide-react";
import { mockSignup, type MockAuthUser } from "@/lib/mock-auth";
import { useNotifications } from "@/hooks/use-notifications";
import { Button } from "@/components/ui/button";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const INPUT_CLASS =
  "h-11 w-full rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)] px-3.5 text-sm text-[var(--gr-navy-900)] placeholder:text-slate-400 transition-colors hover:border-[var(--gr-border-strong)] focus-visible:border-[var(--gr-emerald-500)] focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-emerald-500)]/20";

export function SignupForm() {
  const { notify } = useNotifications();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdUser, setCreatedUser] = useState<MockAuthUser | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (fullName.trim().length < 2) {
      setError("Please enter your full name.");
      return;
    }
    if (!EMAIL_RE.test(email.trim())) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (!acceptedTerms) {
      setError("Please accept the terms and conditions to continue.");
      return;
    }

    setSubmitting(true);
    try {
      const resp = await mockSignup({ fullName, email });
      setPassword("");
      setConfirmPassword("");
      setCreatedUser(resp.user);
      notify({
        title: "Mock Citizen account preview created",
        message: "No real backend account was created.",
        variant: "info",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="space-y-1.5">
        <h1 className="font-display text-[28px] font-bold leading-tight tracking-tight text-[var(--gr-navy-900)]">
          Create an account
        </h1>
        <p className="text-[13px] text-[var(--gr-text-secondary)]">
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-[var(--gr-emerald-600)] hover:underline">
            Log in
          </Link>
        </p>
      </div>

      <div className="space-y-4">
        {createdUser ? (
          <div className="space-y-3 rounded-lg border border-emerald-200 bg-[var(--gr-emerald-50)] p-4 text-xs text-[var(--gr-forest-900)]">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="h-4 w-4 text-[var(--gr-emerald-600)]" />
              Mock Signup Preview Complete
            </div>
            <p className="leading-relaxed">
              Previewed account for <strong>{createdUser.fullName}</strong> ({createdUser.email}) with role{" "}
              <code className="font-mono">{createdUser.role}</code>. No backend record was created.
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button asChild size="sm" variant="emerald">
                <Link href="/login">Go to Sign in</Link>
              </Button>
              <Button size="sm" variant="outline" onClick={() => setCreatedUser(null)}>
                Create another preview
              </Button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            {error ? (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-lg border border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] px-3 py-2 text-xs text-[var(--gr-danger-fg)]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            ) : null}

            <label className="block space-y-1">
              <span className="text-xs font-semibold text-[var(--gr-navy-900)]">Full name</span>
              <input
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(e) => {
                  setFullName(e.target.value);
                  setError(null);
                }}
                placeholder="Full name"
                className={INPUT_CLASS}
              />
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-semibold text-[var(--gr-navy-900)]">Email address</span>
              <input
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  setError(null);
                }}
                placeholder="Email address"
                className={INPUT_CLASS}
              />
            </label>

            <div className="grid gap-3.5 sm:grid-cols-2">
              <label className="block space-y-1">
                <span className="text-xs font-semibold text-[var(--gr-navy-900)]">Password</span>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      setError(null);
                    }}
                    placeholder="Min 8 chars"
                    className={`${INPUT_CLASS} pr-10`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-1 text-[var(--gr-text-muted)] hover:text-[var(--gr-navy-900)] cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </label>

              <label className="block space-y-1">
                <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
                  Confirm password
                </span>
                <input
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => {
                    setConfirmPassword(e.target.value);
                    setError(null);
                  }}
                  placeholder="Re-enter"
                  className={INPUT_CLASS}
                />
              </label>
            </div>

            <label className="flex items-start gap-2.5 pt-1 text-xs text-[var(--gr-text-secondary)] cursor-pointer">
              <input
                type="checkbox"
                checked={acceptedTerms}
                onChange={(e) => {
                  setAcceptedTerms(e.target.checked);
                  setError(null);
                }}
                className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-[var(--gr-emerald-600)]"
              />
              <span>
                I agree to the terms and conditions and understand GaonReach is a decision-support preview platform.
              </span>
            </label>

            <Button type="submit" variant="emerald" size="lg" className="h-11 w-full rounded-lg text-sm font-semibold" disabled={submitting}>
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Create account
            </Button>

            <p className="pt-1 text-center text-[11px] text-[var(--gr-text-muted)]">
              UI preview only · Creates a Citizen account locally. Passwords are never stored.
            </p>
          </form>
        )}

      </div>
    </div>
  );
}
