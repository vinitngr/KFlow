"use client";

import { useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";

function GuardShell({ label }: { label: string }) {
  return (
    <div className="grid min-h-[60vh] place-items-center px-6">
      <div className="flex items-center gap-3 text-[13px] text-mute">
        <span className="h-4 w-4 animate-spin rounded-full border-2 border-line-2 border-t-brand" />
        {label}
      </div>
    </div>
  );
}

export function AdminGuard({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [mounted, setMounted] = useState(false);

  useEffect(() => setMounted(true), []);

  useEffect(() => {
    if (mounted && ready && !user) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [mounted, ready, user, pathname, router]);

  if (!mounted || !ready) return <GuardShell label="Checking your session…" />;
  if (!user) return <GuardShell label="Redirecting to sign in…" />;
  return <>{children}</>;
}
