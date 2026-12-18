type KFlowLogoProps = {
  size?: number;
  className?: string;
};

/**
 * Bare KFlow mark. The original brand SVG's gradient tile is intentionally
 * omitted so the mark can sit directly on the sidebar or a card surface.
 */
export function KFlowLogo({ size = 32, className }: KFlowLogoProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="7 7 50 50"
      width={size}
      height={size}
      role="img"
      aria-label="KFlow"
      className={className}
    >
      {/* Chat bubble */}
      <path
        d="M22 11 H42 Q53 11 53 22 V33 Q53 44 42 44 H32 L21 54 V44 Q11 44 11 33 V22 Q11 11 22 11 Z"
        fill="currentColor"
      />

      {/* Graduation cap inside the bubble — keep the brand colors so the logo
          still reads as the KFlow Edu mark across light and dark themes. */}
      <polygon points="32,16 46,23 32,30 18,23" fill="#1d4ed8" />
      <path d="M24 27 V33 Q32 38 40 33 V27 L32 30.5 Z" fill="#1d4ed8" />
      <path
        d="M46 23 V32"
        stroke="#1d4ed8"
        strokeWidth="2"
        strokeLinecap="round"
        fill="none"
      />
      <circle cx="46" cy="33.5" r="2.2" fill="#06b6d4" />

      {/* Flow line with a node */}
      <path
        d="M28 53 C36 57 46 55 51 48"
        fill="none"
        stroke="currentColor"
        strokeWidth="3.2"
        strokeLinecap="round"
        opacity="0.9"
      />
      <circle cx="53.5" cy="44.5" r="3.2" fill="#fde047" />
    </svg>
  );
}
