"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { Icon } from "@/components/ui/icons";

function GitHubMark() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M12 .5C5.73.5.5 5.73.5 12a11.5 11.5 0 0 0 7.86 10.92c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.54-3.88-1.54-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.56-.29-5.25-1.28-5.25-5.7 0-1.26.45-2.29 1.19-3.1-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.18 1.18a11 11 0 0 1 5.8 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.84 1.19 3.1 0 4.43-2.7 5.4-5.27 5.69.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 23.5 12C23.5 5.73 18.27.5 12 .5z" />
    </svg>
  );
}

const labelCls = "mb-1.5 block text-[12px] font-semibold text-ink-2";
const inputCls =
  "h-10 w-full rounded-lg border border-line-2 bg-card px-3 text-[13.5px] text-ink outline-none transition-colors placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg";

export function LoginView() {
  const router = useRouter();
  const { data } = useKFlow();
  const { user, pending, error, signIn, signInWithGitHub, clearError } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [next, setNext] = useState("/");

  useEffect(() => {
    const target = new URLSearchParams(window.location.search).get("next");
    if (target && target.startsWith("/")) setNext(target);
  }, []);

  useEffect(() => {
    if (user) router.replace(next);
  }, [user, next, router]);

  const demoAccounts = data.team.slice(0, 3);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const ok = await signIn(email, password);
    if (ok) router.replace(next);
  };

  const github = async () => {
    const ok = await signInWithGitHub();
    if (ok) router.replace(next);
  };

  return (
    <div className="relative flex min-h-screen w-full items-center justify-center overflow-hidden bg-page px-5 py-10">
      <div aria-hidden className="pointer-events-none absolute -top-48 -left-40 h-[460px] w-[460px] rounded-full bg-brand/10 blur-3xl" />
      <div aria-hidden className="pointer-events-none absolute -right-40 -bottom-48 h-[460px] w-[460px] rounded-full bg-success/10 blur-3xl" />

      <div className="relative w-full max-w-[400px]">
        <div className="rounded-2xl border border-line bg-card p-7 shadow-[0_24px_60px_-28px_rgba(9,30,66,.4)]">
          <div className="mb-6 flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-brand to-brand-dark">
              <Icon name="check" size={15} strokeWidth={2} />
            </span>
            <span className="text-[15px] leading-none font-semibold tracking-[-0.01em]">
              KFlow
              <small className="mt-1 block text-[10.5px] font-medium tracking-normal text-mute">Ops layer for Kipps.ai</small>
            </span>
          </div>

          <h1 className="text-[22px] leading-tight font-semibold tracking-[-0.02em]">Sign in</h1>
          <p className="mt-1 mb-5 text-[13px] text-mute">Use your KFlow team account to continue.</p>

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
                onChange={(e) => { setEmail(e.target.value); clearError(); }}
                placeholder="you@kflow.app"
                className={inputCls}
                required
              />
            </div>
            <div>
              <div className="flex items-baseline justify-between">
                <label htmlFor="password" className={labelCls}>Password</label>
                <button type="button" onClick={clearError} className="mb-1.5 text-[11.5px] font-medium text-brand hover:underline">
                  Forgot?
                </button>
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

          <div className="my-5 flex items-center gap-3">
            <span className="h-px flex-1 bg-line" />
            <span className="text-[10.5px] font-semibold tracking-[0.08em] text-mute uppercase">or</span>
            <span className="h-px flex-1 bg-line" />
          </div>

          <button
            type="button"
            onClick={github}
            disabled={pending !== null}
            className="flex h-10 w-full items-center justify-center gap-2 rounded-lg border border-line-2 bg-card text-[13px] font-medium text-ink-2 transition-colors hover:bg-col disabled:pointer-events-none disabled:opacity-60"
          >
            {pending === "github" ? <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-line-2 border-t-brand" /> : <GitHubMark />}
            {pending === "github" ? "Connecting GitHub…" : "Continue with GitHub"}
          </button>

          <p className="mt-5 text-center text-[11.5px] leading-relaxed text-mute">
            Only <span className="font-medium text-ink-2">@kflow.app</span> team members can sign in. Access is managed on the Team page.
          </p>
        </div>

        <div className="mt-3.5 rounded-xl border border-dashed border-line-2 bg-card/60 px-3.5 py-3">
          <div className="mb-1.5 text-[10.5px] font-semibold tracking-[0.07em] text-mute uppercase">Demo access · any password</div>
          <div className="flex flex-wrap gap-1.5">
            {demoAccounts.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => { setEmail(m.email); setPassword("demo1234"); clearError(); }}
                className="rounded-full border border-line-2 bg-card px-2.5 py-1 font-mono text-[11px] text-ink-2 transition-colors hover:border-brand hover:text-brand"
              >
                {m.email}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
