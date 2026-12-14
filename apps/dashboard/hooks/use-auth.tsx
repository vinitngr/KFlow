"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useKFlow } from "./use-kflow";
import type { Member } from "@/lib/types";

const STORAGE_KEY = "kflow.auth.email";
const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

export type AuthUser = Pick<Member, "email" | "name" | "role" | "hue">;

interface AuthContextValue {
  user: AuthUser | null;
  ready: boolean;
  pending: "password" | "github" | null;
  error: string | null;
  signIn: (email: string, password: string) => Promise<boolean>;
  signInWithGitHub: () => Promise<boolean>;
  signOut: () => void;
  clearError: () => void;
}

const Ctx = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const { data, setMe } = useKFlow();
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [pending, setPending] = useState<AuthContextValue["pending"]>(null);
  const [error, setError] = useState<string | null>(null);

  // Restore a previous session once the app has mounted.
  useEffect(() => {
    let saved: string | null = null;
    try {
      saved = window.localStorage.getItem(STORAGE_KEY);
    } catch {
      saved = null;
    }
    const member = saved ? data.team.find((m) => m.email.toLowerCase() === saved!.toLowerCase()) : undefined;
    if (member) {
      setUserEmail(member.email);
      setMe(member.name);
    } else if (saved) {
      try {
        window.localStorage.removeItem(STORAGE_KEY);
      } catch {
        /* ignore */
      }
    }
    setReady(true);
    // Hydrate once from storage; team emails are stable across the preview→live data swap.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const complete = useCallback(
    (member: Member) => {
      setUserEmail(member.email);
      setMe(member.name);
      setPending(null);
      setError(null);
      try {
        window.localStorage.setItem(STORAGE_KEY, member.email);
      } catch {
        /* ignore */
      }
    },
    [setMe]
  );

  const signIn = useCallback(
    async (email: string, password: string) => {
      setError(null);
      setPending("password");
      await wait(650);

      const clean = email.trim().toLowerCase();
      const member = data.team.find((m) => m.email.toLowerCase() === clean);
      if (!member) {
        setPending(null);
        setError(`No KFlow account for “${email.trim() || "that email"}”. Use your @kflow.app team email.`);
        return false;
      }
      if (password.trim().length < 4) {
        setPending(null);
        setError("Enter your password (at least 4 characters).");
        return false;
      }
      complete(member);
      return true;
    },
    [complete, data.team]
  );

  const signInWithGitHub = useCallback(async () => {
    setError(null);
    setPending("github");
    await wait(700);

    // Demo: a real GitHub OAuth callback would hand us the account's verified email,
    // which we would match against the team exactly like the password flow.
    const member = data.team.find((m) => m.role === "Admin") ?? data.team[0];
    if (!member) {
      setPending(null);
      setError("No KFlow team account is linked to this GitHub organisation yet.");
      return false;
    }
    complete(member);
    return true;
  }, [complete, data.team]);

  const signOut = useCallback(() => {
    setUserEmail(null);
    setPending(null);
    setError(null);
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
  }, []);

  const clearError = useCallback(() => setError(null), []);

  const member = userEmail
    ? data.team.find((m) => m.email.toLowerCase() === userEmail.toLowerCase())
    : undefined;
  const user: AuthUser | null = member
    ? { email: member.email, name: member.name, role: member.role, hue: member.hue }
    : null;

  const value = useMemo(
    () => ({ user, ready, pending, error, signIn, signInWithGitHub, signOut, clearError }),
    [user, ready, pending, error, signIn, signInWithGitHub, signOut, clearError]
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
