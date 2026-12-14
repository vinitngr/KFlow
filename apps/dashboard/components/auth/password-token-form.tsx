"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { AuthCard } from "@/components/auth/auth-card";
import { apiErrorMessage } from "@/lib/api-error";

const labelCls = "mb-1.5 block text-[12px] font-semibold text-ink-2";
const inputCls =
  "h-10 w-full rounded-lg border border-line-2 bg-card px-3 text-[13.5px] text-ink outline-none transition-colors placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg";

export type PasswordTokenMode = "reset" | "setup";

interface PasswordTokenFormProps {
  mode: PasswordTokenMode;
  token: string;
}

const copy = {
  reset: {
    title: "Choose a new password",
    subtitle: "Your reset link can be used once and expires in one hour.",
    action: "Reset password",
    doneTitle: "Password reset",
    done: "Your password has been updated. Sign in with your new password.",
  },
  setup: {
    title: "Set your password",
    subtitle: "Finish setting up your KFlow account.",
    action: "Set password",
    doneTitle: "Account ready",
    done: "Your password is set. You can sign in to KFlow now.",
  },
} satisfies Record<PasswordTokenMode, Record<string, string>>;

export function PasswordTokenForm({ mode, token }: PasswordTokenFormProps) {
  const c = copy[mode];
  const endpoint = mode === "reset" ? "/api/auth/reset-password" : "/api/auth/setup-password";

  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  if (!token) {
    return (
      <AuthCard title="Link not valid" subtitle="This password link is missing its token.">
        <p className="text-[12.5px] leading-relaxed text-mute">
          Ask a KFlow admin for a new invite or reset link.
        </p>
        <Link
          href="/login"
          className="mt-5 flex h-10 items-center justify-center rounded-lg border border-line-2 bg-card text-[13px] font-medium text-ink-2 transition-colors hover:bg-col"
        >
          Back to sign in
        </Link>
      </AuthCard>
    );
  }

  if (done) {
    return (
      <AuthCard title={c.doneTitle} subtitle={c.done}>
        <Link
          href="/login"
          className="flex h-10 items-center justify-center rounded-lg bg-brand text-[13.5px] font-semibold text-page transition-colors hover:bg-brand-dark"
        >
          Continue to sign in
        </Link>
      </AuthCard>
    );
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError("Use at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setError("The two passwords do not match.");
      return;
    }
    setPending(true);
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ token, password }),
      });
      if (!response.ok) {
        setError(await apiErrorMessage(response, "This link is invalid or has expired."));
        return;
      }
      setDone(true);
    } catch {
      setError("Could not reach the KFlow API. Make sure the API server is running.");
    } finally {
      setPending(false);
    }
  };

  return (
    <AuthCard title={c.title} subtitle={c.subtitle}>
      {error ? (
        <div role="alert" className="mb-4 rounded-lg bg-danger-bg px-3 py-2.5 text-[12.5px] leading-snug text-danger">
          {error}
        </div>
      ) : null}
      <form onSubmit={submit} className="grid gap-3.5">
        <div>
          <label htmlFor="password" className={labelCls}>New password</label>
          <input
            id="password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => { setPassword(e.target.value); setError(null); }}
            placeholder="At least 8 characters"
            minLength={8}
            className={inputCls}
            required
          />
        </div>
        <div>
          <label htmlFor="confirm" className={labelCls}>Confirm password</label>
          <input
            id="confirm"
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => { setConfirm(e.target.value); setError(null); }}
            placeholder="Repeat your password"
            minLength={8}
            className={inputCls}
            required
          />
        </div>
        <button
          type="submit"
          disabled={pending}
          className="mt-1 flex h-10 items-center justify-center gap-2 rounded-lg bg-brand text-[13.5px] font-semibold text-page transition-colors hover:bg-brand-dark disabled:pointer-events-none disabled:opacity-60"
        >
          {pending ? <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/40 border-t-white" /> : null}
          {pending ? "Saving…" : c.action}
        </button>
      </form>
    </AuthCard>
  );
}
