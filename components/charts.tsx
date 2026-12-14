const C = {
  line: "var(--color-line)",
  line2: "var(--color-line-2)",
  mute: "var(--color-mute)",
  ink2: "var(--color-ink-2)",
  brand: "var(--color-brand)",
  brandDark: "var(--color-brand-dark)",
  success: "var(--color-success)",
  amber: "var(--color-amber)",
  card: "var(--color-card)",
};

export function Bars({ labels, a, b }: { labels: string[]; a: number[]; b: number[] }) {
  const W = 560;
  const H = 230;
  const P = { l: 34, r: 12, t: 24, b: 28 };
  const rawMax = Math.max(...a.map((v, i) => v + b[i]));
  const max = Math.ceil((rawMax * 1.18) / 20) * 20 || 20;
  const iw = W - P.l - P.r;
  const ih = H - P.t - P.b;
  const bw = iw / labels.length;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Conversations over time">
      <defs>
        <linearGradient id="kflow-bar-ai" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={C.brand} />
          <stop offset="1" stopColor={C.brandDark} />
        </linearGradient>
      </defs>
      {Array.from({ length: 5 }, (_, g) => {
        const y = P.t + ih - (ih * g) / 4;
        return (
          <g key={g}>
            <line x1={P.l} x2={W - P.r} y1={y} y2={y} stroke={C.line} strokeDasharray={g ? "3 3" : undefined} />
            <text x={P.l - 6} y={y + 4} textAnchor="end" fontSize="10" fill={C.mute}>
              {Math.round((max * g) / 4)}
            </text>
          </g>
        );
      })}
      {labels.map((l, i) => {
        const x = P.l + i * bw + bw * 0.22;
        const w = bw * 0.56;
        const ha = (ih * a[i]) / max;
        const hb = (ih * b[i]) / max;
        const top = P.t + ih - ha - hb;
        return (
          <g key={l}>
            <rect x={x} y={P.t + ih - ha} width={w} height={ha} fill="url(#kflow-bar-ai)" rx="2">
              <title>{`${l}: ${a[i]} resolved by AI`}</title>
            </rect>
            <rect x={x} y={top} width={w} height={hb} fill={C.amber} rx="3">
              <title>{`${l}: ${b[i]} escalated`}</title>
            </rect>
            <text x={x + w / 2} y={top - 6} textAnchor="middle" fontSize="9.5" fill={C.mute}>
              {a[i] + b[i]}
            </text>
            <text x={x + w / 2} y={H - 8} textAnchor="middle" fontSize="10.5" fill={C.mute}>
              {l}
            </text>
          </g>
        );
      })}
      <line x1={P.l} x2={W - P.r} y1={P.t + ih} y2={P.t + ih} stroke={C.line2} />
    </svg>
  );
}

export function AreaLine({ vals, labels }: { vals: number[]; labels: string[] }) {
  const W = 560;
  const H = 210;
  const P = { l: 34, r: 14, t: 18, b: 26 };
  const lo = Math.floor((Math.min(...vals) - 0.06) * 10) / 10;
  const hi = Math.ceil((Math.max(...vals) + 0.06) * 10) / 10;
  const span = hi - lo || 1;
  const iw = W - P.l - P.r;
  const ih = H - P.t - P.b;
  const x = (i: number) => P.l + (i * iw) / (vals.length - 1);
  const y = (v: number) => P.t + ih - ((v - lo) / span) * ih;
  const pts = vals.map((v, i) => `${x(i)},${y(v)}`).join(" ");
  const area = `${P.l},${P.t + ih} ${pts} ${W - P.r},${P.t + ih}`;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => lo + span * f);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Rating trend">
      <defs>
        <linearGradient id="kflow-area" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={C.success} stopOpacity="0.22" />
          <stop offset="1" stopColor={C.success} stopOpacity="0.02" />
        </linearGradient>
      </defs>
      {ticks.map((t, i) => {
        const yy = P.t + ih - (ih * i) / (ticks.length - 1);
        return (
          <g key={i}>
            <line x1={P.l} x2={W - P.r} y1={yy} y2={yy} stroke={C.line} strokeDasharray={i ? "3 3" : undefined} />
            <text x={P.l - 6} y={yy + 4} textAnchor="end" fontSize="10" fill={C.mute}>
              {t.toFixed(1)}
            </text>
          </g>
        );
      })}
      <polygon points={area} fill="url(#kflow-area)" />
      <polyline fill="none" stroke={C.success} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" points={pts} />
      {vals.map((v, i) => (
        <g key={i}>
          <circle cx={x(i)} cy={y(v)} r="3.5" fill={C.card} stroke={C.success} strokeWidth="2">
            <title>{`${labels[i]}: ${v} / 5`}</title>
          </circle>
          <text x={x(i)} y={y(v) - 9} textAnchor="middle" fontSize="9.5" fill={C.ink2}>
            {v.toFixed(1)}
          </text>
        </g>
      ))}
      <text x={P.l} y={H - 7} fontSize="10" fill={C.mute}>
        {labels[0]}
      </text>
      <text x={W - P.r} y={H - 7} textAnchor="end" fontSize="10" fill={C.mute}>
        {labels[labels.length - 1]}
      </text>
      <line x1={P.l} x2={W - P.r} y1={P.t + ih} y2={P.t + ih} stroke={C.line2} />
    </svg>
  );
}

export function Spark({ values, color = "var(--color-brand)" }: { values: number[]; color?: string }) {
  const w = 70;
  const h = 22;
  const max = Math.max(...values, 1);
  const pts = values.map((v, i) => `${i * (w / (values.length - 1))},${h - 2 - (v / max) * (h - 4)}`).join(" ");
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`}>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}
