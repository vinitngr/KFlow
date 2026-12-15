"use client";

/** Mock image attachment row for the template compose form. */
export function ImageAttach({
  imageUrl,
  fileName,
  onPick,
}: {
  imageUrl: string | null;
  fileName: string | null;
  onPick: (file: File | null) => void;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-3 rounded-lg border border-dashed border-line-2 px-3 py-2.5 transition-colors hover:border-brand/60">
      <input
        type="file"
        accept="image/*"
        className="sr-only"
        onChange={(e) => onPick(e.target.files?.[0] ?? null)}
      />
      {imageUrl ? (
        // eslint-disable-next-line @next/next/no-img-element -- local mock object URL, not an optimization target
        <img src={imageUrl} alt="" className="h-10 w-14 flex-none rounded object-cover" />
      ) : (
        <span className="grid h-10 w-14 flex-none place-items-center rounded border border-line-2 bg-col text-mute">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round">
            <rect x="2" y="2" width="12" height="12" rx="2" />
            <circle cx="6" cy="6" r="1.2" />
            <path d="m2.5 11.5 3.5-3 3 2.5 2-1.5 2.5 2" />
          </svg>
        </span>
      )}
      <span className="min-w-0">
        <b className="block truncate text-[12.5px] font-medium">{fileName ?? "Attach an image"}</b>
        <span className="text-[11px] text-mute">
          {fileName ? "Click to replace · nothing is uploaded yet" : "PNG or JPG · mock upload, nothing leaves this page"}
        </span>
      </span>
      {fileName ? (
        <button
          className="ml-auto flex-none text-xs font-medium text-danger hover:underline"
          onClick={(e) => {
            e.preventDefault();
            e.stopPropagation();
            onPick(null);
          }}
        >
          Remove
        </button>
      ) : null}
    </label>
  );
}
