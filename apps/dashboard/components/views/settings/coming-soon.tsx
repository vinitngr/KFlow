import type { ReactNode } from "react";

/**
 * Diagonal striped ribbon across a card's top-right corner, with the content
 * underneath made inert. Used for sections that exist as UI reference only.
 */
export function ComingSoon({ children, label = "Coming soon" }: { children: ReactNode; label?: string }) {
  return (
    <div className="relative">
      <span
        aria-hidden
        className="absolute top-[24px] -right-[44px] z-10 w-[150px] rotate-45 bg-[repeating-linear-gradient(135deg,#5b6b82_0_7px,#8395ad_7px_14px)] py-[3px] text-center text-[9.5px] font-bold tracking-[0.16em] text-white uppercase shadow-md"
      >
        {label}
      </span>
      <div aria-disabled="true" className="pointer-events-none opacity-60 select-none">
        {children}
      </div>
    </div>
  );
}
