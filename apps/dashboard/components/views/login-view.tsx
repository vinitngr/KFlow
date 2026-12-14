"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { AuthCard } from "@/components/auth/auth-card";

const labelCls = "mb-1.5 block text-[12px] font-semibold text-ink-2";
const inputCls =
  "h-10 w-full rounded-lg border border-line-2 bg-card px-3 text-[13.5px] text-ink outline-none transition-colors placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg";

export function LoginView({ next }: { next: string }) {
  const router = useRouter();
  const { user, pending, error, signIn, clearError } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  useEffect(() => {
    if (user) router.replace(next);
  }, [user, next, router]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const ok = await signIn(email, password);
    if (ok) router.replace(next);
  };

  return (
    <AuthCard title="Sign in" subtitle="Use your KFlow account to continue.">
      {error ? (
        <div role="alert" className="mb-4 rounded-lg bg-danger-bg px-3 py-2.5 text-[12.5px] leading-snug text-danger">
          {error}
        </div>
      ) : null}

      <form onSubmit={submit} className="grid gap-3.5">
        <div>
          <label htmlFor="email" className={labelCls}>Email</label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            value={email}
            onChange={(e) => { setEmail(e.target.value); clearError(); }}
            placeholder="you@company.com"
            className={inputCls}
            required
          />
        </div>
        <div>
          <div className="flex items-baseline justify-between">
            <label htmlFor="password" className={labelCls}>Password</label>
            <Link href="/forgot-password" className="mb-1.5 text-[11.5px] font-medium text-brand hover:underline">
              Forgot password?
            </Link>
          </div>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => { setPassword(e.target.value); clearError(); }}
            placeholder="••••••••"
            className={inputCls}
            required
          />
        </div>

        <button
          type="submit"
          disabled={pending !== null}
          className="mt-1 flex h-10 items-center justify-center gap-2 rounded-lg bg-brand text-[13.5px] font-semibold text-page transition-colors hover:bg-brand-dark disabled:pointer-events-none disabled:opacity-60"
        >
          {pending === "password" ? <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/40 border-t-white" /> : null}
          {pending === "password" ? "Signing in…" : "Sign in"}
        </button>
      </form>

      <p className="mt-5 text-center text-[11.5px] leading-relaxed text-mute">
        Need an account? Ask a KFlow admin to send you an invite.
      </p>
    </AuthCard>
  );
}
