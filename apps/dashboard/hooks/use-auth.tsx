"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { apiErrorMessage } from "@/lib/api-error";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  role: string;
  hue: string | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  ready: boolean;
  pending: "password" | null;
  error: string | null;
  signIn: (email: string, password: string) => Promise<boolean>;
  signOut: () => Promise<void>;
  clearError: () => void;
}

const Ctx = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);
  const [pending, setPending] = useState<AuthContextValue["pending"]>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function loadSession() {
      try {
        const response = await fetch("/api/auth/me", { cache: "no-store" });
        if (response.ok) {
          const body = (await response.json()) as { user?: AuthUser };
          if (!cancelled) setUser(body.user ?? null);
        } else if (!cancelled) {
          setUser(null);
        }
      } catch {
        if (!cancelled) setUser(null);
      } finally {
        if (!cancelled) setReady(true);
      }
    }
    void loadSession();
    return () => {
      cancelled = true;
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    setError(null);
    setPending("password");
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        setError(await apiErrorMessage(response, "Unable to sign in. Check your email and password."));
        return false;
      }
      const body = (await response.json()) as { user: AuthUser };
      setUser(body.user);
      return true;
    } catch {
      setError("Could not reach the KFlow API. Make sure the API server is running.");
      return false;
    } finally {
      setPending(null);
    }
  }, []);

  const signOut = useCallback(async () => {
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } catch {
      /* the local session is still cleared below */
    }
    setUser(null);
    setError(null);
  }, []);

  const clearError = useCallback(() => setError(null), []);

  const value = useMemo(
    () => ({ user, ready, pending, error, signIn, signOut, clearError }),
    [user, ready, pending, error, signIn, signOut, clearError]
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
