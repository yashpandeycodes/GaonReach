"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  Ambulance,
  Eye,
  EyeOff,
  Loader2,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { useAppStore } from "@/store/app-store";
import { useNotifications } from "@/hooks/use-notifications";
import { setAuthTokenProvider } from "@/services/api-client";
import type { UserRole } from "@/lib/types";
import { Button } from "@/components/ui/button";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const SESSION_TOKEN_KEY = "gaonreach_access_token";
const SESSION_ROLE_KEY = "gaonreach_user_role";

const INPUT_CLASS =
  "h-11 w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 text-sm text-slate-900 placeholder:text-slate-400 transition-colors hover:border-emerald-300 focus-visible:border-emerald-600 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/20";

function persistSession(accessToken: string, role: UserRole) {
  window.sessionStorage.setItem(SESSION_TOKEN_KEY, accessToken);
  window.sessionStorage.setItem(SESSION_ROLE_KEY, role);
  const secureFlag = window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `gr_session=${encodeURIComponent(accessToken)}; path=/; max-age=3600; SameSite=Lax${secureFlag}`;
  document.cookie = `gr_role=${encodeURIComponent(role)}; path=/; max-age=3600; SameSite=Lax${secureFlag}`;
  setAuthTokenProvider(() => window.sessionStorage.getItem(SESSION_TOKEN_KEY));
}

export function clearGaonReachSession() {
  if (typeof window === "undefined") return;
  window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
  window.sessionStorage.removeItem(SESSION_ROLE_KEY);
  document.cookie = "gr_session=; path=/; max-age=0; SameSite=Lax";
  document.cookie = "gr_role=; path=/; max-age=0; SameSite=Lax";
  setAuthTokenProvider(null);
}

export function LoginForm() {
  const router = useRouter();
  const setActiveRole = useAppStore((s) => s.setActiveRole);
  const { notify } = useNotifications();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

    const supaUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
    const supaAnon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
    if (!supaUrl || !supaAnon) {
      setError(
        "Authentication service is not configured yet. You can explore using one of the Demo Access options below.",
      );
      return;
    }

    setSubmitting(true);
    try {
      const resp = await fetch(`${supaUrl}/auth/v1/token?grant_type=password`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: supaAnon,
        },
        body: JSON.stringify({ email: email.trim(), password }),
      });
      const data = (await resp.json()) as {
        access_token?: string;
        error_description?: string;
        msg?: string;
        user?: { user_metadata?: { role?: string } };
      };

      if (!resp.ok || !data.access_token) {
        setError(data.error_description || data.msg || "Invalid email or password.");
        return;
      }

      const rawRole = data.user?.user_metadata?.role;
      const role: UserRole =
        rawRole === "administrator" || rawRole === "admin"
          ? "admin"
          : rawRole === "emergency_responder" || rawRole === "emergency"
            ? "emergency"
            : "citizen";

      persistSession(data.access_token, role);
      setActiveRole(role);
      setPassword("");
      notify({
        title: "Signed in successfully",
        message: "Your authenticated session is active.",
        variant: "success",
      });
      router.push(role === "admin" ? "/verification" : role === "emergency" ? "/emergency" : "/reports");
    } catch {
      setError("Unable to reach the authentication server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoAccess = (role: UserRole, target: string, label: string) => {
    clearGaonReachSession();
    setActiveRole(role);
    const secureFlag = window.location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `gr_role=${encodeURIComponent(role)}; path=/; max-age=3600; SameSite=Lax${secureFlag}`;
    notify({
      title: `Demo Access: ${label}`,
      message: "Viewing platform in guided preview mode.",
      variant: "info",
    });
    router.push(target);
  };

  const handleJudgeAdminDemo = async () => {
    const judgeEmail = process.env.NEXT_PUBLIC_JUDGE_ADMIN_EMAIL;
    const judgePassword = process.env.NEXT_PUBLIC_JUDGE_ADMIN_PASSWORD;
    const supaUrl = (process.env.NEXT_PUBLIC_SUPABASE_URL || "").replace(/\/$/, "");
    const supaAnon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "";

    if (!judgeEmail || !judgePassword || !supaUrl || !supaAnon) {
      handleDemoAccess("admin", "/verification", "Admin");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const resp = await fetch(`${supaUrl}/auth/v1/token?grant_type=password`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: supaAnon,
        },
        body: JSON.stringify({ email: judgeEmail, password: judgePassword }),
      });
      const data = (await resp.json()) as { access_token?: string };
      if (!resp.ok || !data.access_token) {
        setError("Judge demo login failed. Please sign in manually above.");
        return;
      }
      persistSession(data.access_token, "admin");
      setActiveRole("admin");
      notify({
        title: "Judge Admin Signed In",
        message: "Authenticated Supabase JWT active for verification.",
        variant: "success",
      });
      router.push("/verification");
    } catch {
      setError("Unable to reach authentication server.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="space-y-1.5">
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-slate-900">
          Sign in to Gaon<span className="text-emerald-600">Reach</span>
        </h1>
        <p className="text-sm text-slate-600">
          New here?{" "}
          <Link href="/signup" className="font-semibold text-emerald-700 hover:underline">
            Create an account
          </Link>
        </p>
      </div>

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        ) : null}

        <label className="block space-y-1.5">
          <span className="text-xs font-semibold text-slate-800">Email address</span>
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              setError(null);
            }}
            placeholder="you@example.com"
            className={INPUT_CLASS}
          />
        </label>

        <label className="block space-y-1.5">
          <span className="text-xs font-semibold text-slate-800">Password</span>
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
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute inset-y-0 right-2.5 flex items-center text-slate-400 hover:text-slate-700 cursor-pointer"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </label>

        <Button
          type="submit"
          disabled={submitting}
          className="h-11 w-full rounded-xl bg-gradient-to-r from-emerald-700 to-emerald-600 text-sm font-semibold text-white shadow-sm hover:from-emerald-800 hover:to-emerald-700"
        >
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Signing in…
            </>
          ) : (
            "Sign in"
          )}
        </Button>
      </form>

      {/* Explicit Demo Access Options inside Sign In */}
      <div className="space-y-3 pt-2">
        <div className="relative flex items-center">
          <div className="flex-grow border-t border-slate-200" />
          <span className="mx-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Or explore with Demo Access
          </span>
          <div className="flex-grow border-t border-slate-200" />
        </div>

        <p className="text-center text-[11px] font-medium text-amber-700">
          Only for hackathon judges. Will remove demo logins later.
        </p>

        <div className="grid gap-2 sm:grid-cols-3">
          <button
            type="button"
            onClick={() => handleDemoAccess("citizen", "/reports", "Citizen")}
            className="flex flex-col items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2.5 text-center transition hover:border-emerald-400 hover:bg-emerald-50 cursor-pointer"
          >
            <UserCheck className="h-4 w-4 text-emerald-700" />
            <span className="text-xs font-semibold text-slate-800">Citizen</span>
          </button>
          <button
            type="button"
            onClick={() => handleDemoAccess("emergency", "/emergency", "Responder")}
            className="flex flex-col items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2.5 text-center transition hover:border-amber-400 hover:bg-amber-50 cursor-pointer"
          >
            <Ambulance className="h-4 w-4 text-amber-600" />
            <span className="text-xs font-semibold text-slate-800">Responder</span>
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={() => void handleJudgeAdminDemo()}
            className="flex flex-col items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2.5 text-center transition hover:border-teal-400 hover:bg-teal-50 disabled:opacity-60 cursor-pointer"
          >
            <ShieldCheck className="h-4 w-4 text-teal-700" />
            <span className="text-xs font-semibold text-slate-800">Panchayat</span>
          </button>
        </div>
      </div>
    </div>
  );
}
