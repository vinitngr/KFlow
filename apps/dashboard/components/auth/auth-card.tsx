import type { ReactNode } from "react";
import { KFlowLogo } from "@/components/ui/kflow-logo";

interface AuthCardProps {
  title: string;
  subtitle: string;
  children: ReactNode;
}

export function AuthCard({ title, subtitle, children }: AuthCardProps) {
  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-page bg-[linear-gradient(180deg,var(--color-col)_0%,var(--color-page)_38%)] px-5 py-10">
      <div className="w-full max-w-[400px]">
        <div className="rounded-xl border border-line bg-card p-7">
          <div className="mb-6 flex items-center gap-2.5">
            <KFlowLogo size={34} className="text-ink" />
            <span className="text-[15px] leading-none font-semibold tracking-[-0.01em]">KFlow</span>
          </div>

          <h1 className="text-[22px] leading-tight font-semibold tracking-[-0.02em]">{title}</h1>
          <p className="mt-1 mb-5 text-[13px] text-mute">{subtitle}</p>

          {children}
        </div>
      </div>
    </div>
  );
}
