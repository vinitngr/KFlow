"use client";

/** Body text with any still-unresolved {{tokens}} shown as amber chips. */
function BodyText({ body }: { body: string }) {
  const parts = body.split(/({{\w+}})/g);
  return (
    <p className="text-[13px] leading-relaxed whitespace-pre-wrap text-[#111b21]">
      {parts.map((part, i) => {
        const m = part.match(/^{{(\w+)}}$/);
        if (!m) return <span key={i}>{part}</span>;
        return (
          <span
            key={i}
            className="inline-flex items-center rounded bg-[#fdecc8] px-1 align-baseline font-mono text-[11px] font-semibold text-[#8a6100]"
          >
            {m[1]}
          </span>
        );
      })}
    </p>
  );
}

/** What a learner receives — a WhatsApp bubble inside a mini phone frame. */
export function WhatsAppPreview({
  body,
  hasImage,
  imageUrl,
}: {
  body: string;
  hasImage: boolean;
  imageUrl: string | null;
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-line">
      <div className="flex items-center gap-2.5 bg-[#075e54] px-3.5 py-2.5">
        <span className="grid h-7 w-7 flex-none place-items-center rounded-full bg-white/15 text-[10px] font-bold text-white">
          KF
        </span>
        <span className="min-w-0">
          <b className="block text-[12.5px] leading-tight text-white">KFlow</b>
          <span className="text-[10.5px] text-white/70">broadcast list · mock preview</span>
        </span>
        <span className="ml-auto flex-none text-[10.5px] font-medium text-white/70">now</span>
      </div>
      <div className="bg-[#efe7dd] px-3 py-4">
        <div className="ml-auto w-[85%] rounded-lg rounded-tr-[3px] bg-[#d9fdd3] px-2.5 py-2 shadow-[0_1px_1px_rgba(11,20,26,.13)]">
          {hasImage ? (
            imageUrl ? (
              // eslint-disable-next-line @next/next/no-img-element -- local mock object URL, not an optimization target
              <img src={imageUrl} alt="" className="mb-1.5 h-32 w-full rounded-md object-cover" />
            ) : (
              <div className="mb-1.5 grid h-24 place-items-center rounded-md border border-dashed border-[#8696a0]/70 bg-white/50 text-[11px] text-[#54656f]">
                image attaches here
              </div>
            )
          ) : null}
          <BodyText body={body} />
          <div className="mt-0.5 flex justify-end">
            <svg width="15" height="10" viewBox="0 0 16 11" fill="none" stroke="#53bdeb" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round">
              <path d="m1 5.5 3 3 5-6" />
              <path d="m6.5 8.5 4.5-5.5" />
            </svg>
          </div>
        </div>
      </div>
    </div>
  );
}
