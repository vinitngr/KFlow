"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AuthCard } from "@/components/auth/auth-card";
import { apiErrorMessage } from "@/lib/api-error";

const labelCls = "mb-1.5 block text-[12px] font-semibold text-ink-2";
const inputCls =
  "h-10 w-full rounded-lg border border-line-2 bg-card px-3 text-[13.5px] text-ink outline-none transition-colors placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg";

/** First-run claim (Rancher-style bootstrap): the person who opens the
 * printed setup URL becomes the workspace Owner. The token is single-use;
 * after claiming, the dashboard is signed in immediately. */
export function ClaimOwnerForm({ token }: { token: string }) {
  const router = useRouter();
  const [status, setStatus] = useState<"checking" | "valid" | "invalid">("checking");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setStatus("invalid");
      return;
    }
    let cancelled = false;
    async function check() {
      try {
        const response = await fetch(`/api/auth/claim-owner?token=${encodeURIComponent(token)}`, {
          cache: "no-store",
        });
        const body = (await response.json()) as { valid?: boolean };
        if (!cancelled) setStatus(body.valid ? "valid" : "invalid");
      } catch {
        if (!cancelled) setStatus("invalid");
      }
    }
    void check();
    return () => {
      cancelled = true;
    };
  }, [token]);

  if (status === "checking") {
    return (
      <AuthCard title="Checking setup link…" subtitle="One moment.">
        <div className="h-20" />
      </AuthCard>
    );
  }

  if (status === "invalid") {
    return (
      <AuthCard
        title="Setup link not valid"
        subtitle="This workspace has already been claimed, or the link is wrong."
      >
        <p className="text-[12.5px] leading-relaxed text-mute">
          If you are the workspace owner, sign in with your account. Otherwise ask the
          owner to invite you from Admin → Team.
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

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!name.trim()) {
      setError("Add your name.");
      return;
    }
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setError("Use at least 8 characters for the password.");
      return;
    }
    if (password !== confirm) {
      setError("The two passwords do not match.");
      return;
    }
    setPending(true);
    try {
      const response = await fetch("/api/auth/claim-owner", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ token, email: email.trim(), name: name.trim(), password }),
      });
      if (!response.ok) {
        setError(await apiErrorMessage(response, "This setup link is not valid."));
        return;
      }
      // Claiming signs you in — the session cookie is set by the API.
      router.replace("/");
      router.refresh();
    } catch {
      setError("Could not reach the KFlow API. Make sure the API server is running.");
    } finally {
      setPending(false);
    }
  };

  return (
    <AuthCard
      title="Set up your workspace"
      subtitle="You're the first one here: pick your email and password to become the Owner."
    >
      {error ? (
        <div role="alert" className="mb-4 rounded-lg bg-danger-bg px-3 py-2.5 text-[12.5px] leading-snug text-danger">
          {error}
        </div>
      ) : null}
      <form onSubmit={submit} className="grid gap-3.5">
        <div>
          <label htmlFor="name" className={labelCls}>Your name</label>
          <input
            id="name"
            value={name}
            onChange={(e) => { setName(e.target.value); setError(null); }}
            placeholder="e.g. Vinit"
            autoComplete="name"
            className={inputCls}
            required
          />
        </div>
        <div>
          <label htmlFor="email" className={labelCls}>Email</label>
          <input
            id="email"
            type="email"
            value={email}
            onChange={(e) => { setEmail(e.target.value); setError(null); }}
            placeholder="you@yourdomain.com"
            autoComplete="username"
            className={inputCls}
            required
          />
        </div>
        <div>
          <label htmlFor="password" className={labelCls}>Password</label>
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
          {pending ? "Setting up…" : "Create owner account"}
        </button>
      </form>
    </AuthCard>
  );
}
