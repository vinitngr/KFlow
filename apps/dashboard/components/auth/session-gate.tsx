"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";

function GateShell({ label }: { label: string }) {
  return (
    <div className="grid min-h-screen w-full place-items-center bg-page px-6">
      <div className="flex items-center gap-3 text-[13px] text-mute">
        <span className="h-4 w-4 animate-spin rounded-full border-2 border-line-2 border-t-brand" />
        {label}
      </div>
    </div>
  );
}

/**
 * Client-side fallback for an expired or revoked session. The Next.js proxy
 * already validates the cookie before rendering; this catches a session that
 * expires while the tab is open.
 */
export function SessionGate({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (ready && !user) {
      const next = pathname && pathname !== "/" ? `?next=${encodeURIComponent(pathname)}` : "";
      router.replace(`/login${next}`);
    }
  }, [ready, user, pathname, router]);

  if (!ready || !user) return <GateShell label="Checking your session…" />;
  return <>{children}</>;
}
