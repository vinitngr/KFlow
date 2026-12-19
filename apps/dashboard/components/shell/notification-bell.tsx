"use client";

import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/ui/icons";
import { useNotifications } from "@/hooks/use-notifications";

export function NotificationBell() {
  const { items, unread, read, pickUp, resolve } = useNotifications();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const menuRef = useRef<HTMLDivElement>(null);

  // Close on outside click / Escape like any other dropdown.
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      if (!menuRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  return (
    <div ref={menuRef} className="relative">
      <button type="button" onClick={() => setOpen(!open)} aria-label={`Notifications${unread ? `, ${unread} unread` : ""}`} aria-expanded={open}
        className="relative grid h-8 w-8 place-items-center rounded-full border border-line bg-card text-ink-2 shadow-sm hover:border-line-2">
        <Icon name="bell" size={16} />
        {unread > 0 && <span className="absolute -top-1 -right-1 min-w-4 rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white">{unread}</span>}
      </button>
      {open && <div className="absolute top-10 right-0 z-40 max-h-[440px] w-[360px] max-w-[calc(100vw-24px)] overflow-y-auto rounded-xl border border-line bg-card shadow-modal">
        <div className="border-b border-line px-4 py-3 text-sm font-semibold">Notifications</div>
        {error && <p className="px-4 py-2 text-xs text-red-600">{error}</p>}
        {items.length === 0 && <p className="px-4 py-6 text-center text-sm text-mute">You’re all caught up.</p>}
        {items.map((item) => {
          const resolved = item.escalationStatus === "resolved";
          const pickedUp = item.escalationStatus === "picked_up";
          return <div key={item.id} className={`border-b border-line px-4 py-3 last:border-0 ${item.readAt ? "" : "bg-brand-bg/40"}`}>
          <div className="flex items-start justify-between gap-2"><b className="text-[13px]">{item.title}</b><time className="shrink-0 text-[10px] text-mute">{new Date(item.createdAt).toLocaleTimeString()}</time></div>
          <p className="mt-1 break-words text-xs text-ink-2">{item.body}</p>
          <div className="mt-2 flex flex-wrap items-center gap-3 text-xs font-medium text-brand-dark">
            {item.kind === "escalation" && item.subjectId && !resolved && !pickedUp && <button type="button" onClick={async () => {
              if (await pickUp(item)) { setError(""); if (item.targetUrl) window.open(item.targetUrl, "_blank", "noopener,noreferrer"); }
              else setError("Could not pick up this chat. It may belong to another teammate.");
            }}>Pick up & open chat</button>}
            {item.targetUrl && <a href={item.targetUrl} target="_blank" rel="noopener noreferrer" onClick={() => void read(item)}>Open chat</a>}
            {item.canResolve && !resolved && <button type="button" onClick={async () => {
              if (await resolve(item)) setError("");
              else setError("Could not resolve this escalation.");
            }}>Mark resolved</button>}
            {resolved && <span className="text-[11px] font-semibold text-mute">Resolved</span>}
            {!item.readAt && <button type="button" onClick={() => void read(item)}>Mark read</button>}
          </div>
        </div>;
        })}
      </div>}
    </div>
  );
}
