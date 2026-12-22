import type { SVGProps } from "react";

type IconName =
  | "grid" | "chat" | "refund" | "demand" | "course" | "team" | "routing" | "activity" | "settings" | "tag"
  | "check" | "bang" | "lock" | "mail" | "bot" | "broadcast" | "call" | "mic" | "user" | "enroll"
  | "edit" | "trash" | "power" | "plug" | "video" | "bell" | "refresh" | "plus" | "arrow-right";

export function Icon({ name, size = 16, strokeWidth = 1.5, ...props }: SVGProps<SVGSVGElement> & { name: IconName; size?: number; strokeWidth?: number }) {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 16 16",
    fill: "none",
    stroke: "currentColor",
    strokeWidth,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    ...props,
  };

  switch (name) {
    case "bell":
      return <svg {...common}><path d="M4 6a4 4 0 018 0v3l1.5 2H2.5L4 9zM6.5 13a1.5 1.5 0 003 0" /></svg>;
    case "grid":
      return <svg {...common}><rect x="2" y="2" width="5" height="5" rx="1" /><rect x="9" y="2" width="5" height="5" rx="1" /><rect x="2" y="9" width="5" height="5" rx="1" /><rect x="9" y="9" width="5" height="5" rx="1" /></svg>;
    case "chat":
      return <svg {...common}><path d="M2.5 3.5h11v7h-6l-3 2.5v-2.5h-2z" /></svg>;
    case "refund":
      return <svg {...common}><path d="M3 8a5 5 0 109-2.8M12 2.5v3h-3" /></svg>;
    case "demand":
      return <svg {...common}><path d="M2 13l4-5 3 2 5-7M10 3h4v4" /></svg>;
    case "course":
      return <svg {...common}><path d="M1.5 6L8 3l6.5 3L8 9zM4 7.5V11c1 1.2 2.5 1.8 4 1.8s3-.6 4-1.8V7.5" /></svg>;
    case "enroll":
      return <svg {...common}><path d="M2 4.5A1.5 1.5 0 013.5 3H12v10H3.5A1.5 1.5 0 012 11.5z" /><path d="M6 6.5h3.5M6 9h2.5" /><path d="M12 5h1.5a.5.5 0 01.5.5v5a.5.5 0 01-.5.5H12" /></svg>;
    case "team":
      return <svg {...common}><circle cx="6" cy="5.5" r="2.5" /><path d="M1.5 13c.4-2.4 2.2-3.7 4.5-3.7s4.1 1.3 4.5 3.7M11 3.5a2.3 2.3 0 010 4.5M12.5 13c-.1-1.5-.7-2.6-1.7-3.3" /></svg>;
    case "routing":
      return <svg {...common}><circle cx="3.5" cy="4" r="1.5" /><circle cx="12.5" cy="12" r="1.5" /><path d="M5 4h4a2.5 2.5 0 010 5H7a2.5 2.5 0 000 5h4" /></svg>;
    case "activity":
      return <svg {...common}><path d="M2 8h3l2-5 2 10 2-5h3" /></svg>;
    case "settings":
      return (
        <svg {...common} viewBox="0 0 24 24">
          <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
          <circle cx="12" cy="12" r="3" />
        </svg>
      );
    case "tag":
      return <svg {...common}><path d="M2.5 2.5h5.2l5.8 5.8-5.2 5.2-5.8-5.8z" /><circle cx="5.5" cy="5.5" r="1" /></svg>;
    case "check":
      return <svg {...common}><path d="M3.5 8.5l3 3 6-6.5" /></svg>;
    case "bang":
      return <svg {...common}><path d="M8 3.5v5M8 12v.5" /></svg>;
    case "lock":
      return <svg {...common}><rect x="3.5" y="7" width="9" height="6.5" rx="1.5" /><path d="M5.5 7V5a2.5 2.5 0 015 0v2" /></svg>;
    case "mail":
      return <svg {...common}><rect x="2" y="3.5" width="12" height="9" rx="1.5" /><path d="M2.5 4.5L8 9l5.5-4.5" /></svg>;
    case "bot":
      return <svg {...common}><rect x="3" y="5" width="10" height="7.5" rx="2" /><path d="M8 2.5V5M6 8.5v.5M10 8.5v.5" /></svg>;
    case "broadcast":
      return <svg {...common}><path d="M2.5 6.5v3h2l3.5 3V3.5l-3.5 3z" /><path d="M11 5.5a4 4 0 010 5" /></svg>;
    case "call":
      return <svg {...common}><path d="M3.5 2.5h2l1 3-1.3 1a8 8 0 004.3 4.3l1-1.3 3 1v2c0 .6-.5 1-1 1A11.5 11.5 0 012.5 3.5c0-.5.4-1 1-1z" /></svg>;
    case "mic":
      return <svg {...common}><rect x="6.5" y="2" width="3" height="7" rx="1.5" /><path d="M4 6.5a4 4 0 008 0M8 10.5V13M6 13h4" /></svg>;
    case "user":
      return <svg {...common}><circle cx="8" cy="5.5" r="2.5" /><path d="M3 13c.5-2.6 2.4-4 5-4s4.5 1.4 5 4" /></svg>;
    case "edit":
      return <svg {...common}><path d="M11.2 2.6l2.2 2.2-7.6 7.6-2.9.7.7-2.9z" /><path d="M9.6 4.2l2.2 2.2" /></svg>;
    case "trash":
      return <svg {...common}><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5" /></svg>;
    case "power":
      return <svg {...common}><path d="M8 2v5" /><path d="M4.5 4.2a5 5 0 107 0" /></svg>;
    case "plug":
      return <svg {...common}><path d="M6 2v4M10 2v4" /><path d="M4 6h8v2a4 4 0 01-4 4 4 4 0 01-4-4z" /><path d="M8 12v2" /></svg>;
    case "video":
      return <svg {...common}><rect x="2" y="4" width="8.5" height="8" rx="1.5" /><path d="M10.5 7l3.5-2v6l-3.5-2z" /></svg>;
    case "refresh":
      return <svg {...common}><path d="M3 8a5 5 0 018.5-3.5M13 8a5 5 0 01-8.5 3.5" /><path d="M11.5 2.5v2h-2M4.5 13.5v-2h2" /></svg>;
    case "plus":
      return <svg {...common}><path d="M8 3v10M3 8h10" /></svg>;
    case "arrow-right":
      return <svg {...common}><path d="M3 8h10M9.5 4.5 13 8l-3.5 3.5" /></svg>;
  }
}

export function Check({ size = 10 }: { size?: number }) {
  return <Icon name="check" size={size} strokeWidth={2.4} />;
}

export function Bang({ size = 10 }: { size?: number }) {
  return <Icon name="bang" size={size} strokeWidth={2.4} />;
}
