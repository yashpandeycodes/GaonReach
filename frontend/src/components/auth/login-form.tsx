"use client";

import { useState } from "react";
import Link from "next/link";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Loader2 } from "lucide-react";
import { mockLogin, type MockAuthUser } from "@/lib/mock-auth";
import { useNotifications } from "@/hooks/use-notifications";
import { Button } from "@/components/ui/button";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const INPUT_CLASS =
  "h-11 w-full rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)] px-3.5 text-sm text-[var(--gr-navy-900)] placeholder:text-slate-400 transition-colors hover:border-[var(--gr-border-strong)] focus-visible:border-[var(--gr-emerald-500)] focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-emerald-500)]/20";

export function LoginForm() {
  const { notify } = useNotifications();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mockUser, setMockUser] = useState<MockAuthUser | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (!EMAIL_RE.test(email.trim())) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const resp = await mockLogin({ email });
      setPassword("");
      setMockUser(resp.user);
      notify({
        title: "Mock sign-in preview complete",
        message: "No real authentication or JWT session was created.",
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
          Welcome back
        </h1>
        <p className="text-[13px] text-[var(--gr-text-secondary)]">
          Don&apos;t have an account?{" "}
          <Link href="/signup" className="font-semibold text-[var(--gr-emerald-600)] hover:underline">
            Create an account
          </Link>
        </p>
      </div>

      <div className="space-y-4">
        {mockUser ? (
          <div className="space-y-3 rounded-lg border border-emerald-200 bg-[var(--gr-emerald-50)] p-4 text-xs text-[var(--gr-forest-900)]">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="h-4 w-4 text-[var(--gr-emerald-600)]" />
              Mock Login Preview Complete
            </div>
            <p className="leading-relaxed">
              Signed in locally as <strong>{mockUser.email}</strong> (preview role:{" "}
              <code className="font-mono">{mockUser.role}</code>). No real backend session was created.
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button asChild size="sm" variant="emerald">
                <Link href="/reports">Open Citizen Reports</Link>
              </Button>
              <Button size="sm" variant="outline" onClick={() => setMockUser(null)}>
                Sign in again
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

            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
                Email address
              </span>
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

            <label className="block space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
                  Password
                </span>
                <button
                  type="button"
                  onClick={() =>
                    notify({
                      title: "Password reset (UI only)",
                      message: "Supabase Auth password recovery will be enabled when backend auth is connected.",
                      variant: "info",
                    })
                  }
                  className="text-[11px] font-medium text-[var(--gr-emerald-600)] hover:underline cursor-pointer"
                >
                  Forgot password?
                </button>
              </div>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    setError(null);
                  }}
                  placeholder="Enter your password"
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

            <Button type="submit" variant="emerald" size="lg" className="h-11 w-full rounded-lg text-sm font-semibold" disabled={submitting}>
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Log in
            </Button>

            <p className="pt-1 text-center text-[11px] text-[var(--gr-text-muted)]">
              UI preview only · Passwords are never stored or transmitted.
            </p>
          </form>
        )}

      </div>
    </div>
  );
}
