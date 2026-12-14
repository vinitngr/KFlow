"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { apiErrorMessage } from "@/lib/api-error";
import type { WorkspaceBranding } from "@/lib/types";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  role: string;
  hue: string | null;
  isActive?: boolean | null;
  /** Personal presence: whether escalations may reach this user. */
  available?: boolean | null;
  createdAt?: string | null;
  updatedAt?: string | null;
  lastLoginAt?: string | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  workspace: WorkspaceBranding | null;
  ready: boolean;
  pending: "password" | null;
  error: string | null;
  signIn: (email: string, password: string) => Promise<boolean>;
  signOut: () => Promise<void>;
  /** Re-read the session (e.g. after the workspace logo changes). */
  refresh: () => Promise<void>;
  clearError: () => void;
}

const Ctx = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [workspace, setWorkspace] = useState<WorkspaceBranding | null>(null);
  const [ready, setReady] = useState(false);
  const [pending, setPending] = useState<AuthContextValue["pending"]>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    try {
      const response = await fetch("/api/auth/me", { cache: "no-store" });
      if (response.ok) {
        const body = (await response.json()) as { user?: AuthUser; workspace?: WorkspaceBranding };
        setUser(body.user ?? null);
        setWorkspace(body.workspace ?? null);
      } else {
        setUser(null);
        setWorkspace(null);
      }
    } catch {
      setUser(null);
      setWorkspace(null);
    } finally {
      setReady(true);
    }
  }, []);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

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
      // Re-read the session so profile timestamps and branding come from /me.
      await loadSession();
      return true;
    } catch {
      setError("Could not reach the KFlow API. Make sure the API server is running.");
      return false;
    } finally {
      setPending(null);
    }
  }, [loadSession]);

  const signOut = useCallback(async () => {
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } catch {
      /* the local session is still cleared below */
    }
    setUser(null);
    setWorkspace(null);
    setError(null);
  }, []);

  const refresh = useCallback(async () => {
    await loadSession();
  }, [loadSession]);

  const clearError = useCallback(() => setError(null), []);

  const value = useMemo(
    () => ({ user, workspace, ready, pending, error, signIn, signOut, refresh, clearError }),
    [user, workspace, ready, pending, error, signIn, signOut, refresh, clearError]
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
