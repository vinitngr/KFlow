"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { AuthCard } from "@/components/auth/auth-card";
import { apiErrorMessage } from "@/lib/api-error";

const labelCls = "mb-1.5 block text-[12px] font-semibold text-ink-2";
const inputCls =
  "h-10 w-full rounded-lg border border-line-2 bg-card px-3 text-[13.5px] text-ink outline-none transition-colors placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg";

interface ForgotPasswordResponse {
  ok?: boolean;
  resetUrl?: string | null;
}

export function ForgotPasswordView() {
  const [email, setEmail] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resetUrl, setResetUrl] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setPending(true);
    try {
      const response = await fetch("/api/auth/forgot-password", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email }),
      });
      if (!response.ok) {
        setError(await apiErrorMessage(response, "Could not start a password reset."));
        return;
      }
      const body = (await response.json()) as ForgotPasswordResponse;
      // Development convenience: the API returns a link when no mailer is set up.
      setResetUrl(body.resetUrl ?? null);
      setSent(true);
    } catch {
      setError("Could not reach the KFlow API. Make sure the API server is running.");
    } finally {
      setPending(false);
    }
  };

  if (sent) {
    return (
      <AuthCard
        title="Check your email"
        subtitle={`If an account exists for ${email.trim()}, a password reset link is on its way.`}
      >
        {resetUrl ? (
          <div className="mb-4 rounded-lg border border-line bg-col px-3 py-2.5 text-[12.5px] leading-snug text-ink-2">
            <p className="mb-1.5 font-medium text-ink">Development mode</p>
            <Link href={resetUrl} className="font-medium text-brand hover:underline">
              Open the reset link
            </Link>
          </div>
        ) : null}
        <p className="text-[12.5px] leading-relaxed text-mute">
          The link expires in one hour and can only be used once. Email delivery is not wired up yet.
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

  return (
    <AuthCard title="Reset your password" subtitle="Enter your email and we will send you a reset link.">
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
            autoComplete="email"
            value={email}
            onChange={(e) => { setEmail(e.target.value); setError(null); }}
            placeholder="you@company.com"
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
          {pending ? "Sending…" : "Send reset link"}
        </button>
      </form>
      <Link href="/login" className="mt-5 block text-center text-[11.5px] font-medium text-brand hover:underline">
        Back to sign in
      </Link>
    </AuthCard>
  );
}
