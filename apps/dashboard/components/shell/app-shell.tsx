"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useKFlow } from "@/hooks/use-kflow";
import { useAuth } from "@/hooks/use-auth";
import { NAV } from "@/lib/nav";
import { cn } from "@/lib/cn";
import { ini, mAgo } from "@/lib/utils";
import { Icon } from "@/components/ui/icons";
import { KFlowLogo } from "@/components/ui/kflow-logo";
import { CallHost } from "./call-host";

export function Sidebar() {
  const pathname = usePathname();
  const { data, me, goAndOpen } = useKFlow();
  const { user, workspace } = useAuth();
  const [logoFailed, setLogoFailed] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const counts = {
    chats: data.chats.filter((c) => c.status === "ESCALATED").length,
    refunds: data.tickets.filter((t) => t.st !== "COMPLETED").length,
    demand: data.demand.filter((d) => d.status === "detected").length,
  };

  const self = data.team.find((m) => m.name === me);
  // Real presence comes from the session; the mock row is only a fallback for
  // views that still run on demo data.
  const available = user?.available ?? self?.status === "active";
  const live = [
    ...data.chats
      .filter((c) => c.status === "ACTIVE")
      .map((c) => ({ k: "chat" as const, id: c.id, by: c.owner ?? "", at: c.lock?.at ?? c.ts, v: "/chats" })),
    ...data.tickets
      .filter((t) => t.lock)
      .map((t) => ({ k: "refund" as const, id: t.id, by: t.lock!.by, at: t.lock!.at, v: "/refunds" })),
  ];

  return (
    <aside className={cn("flex h-screen flex-none flex-col overflow-hidden bg-nav text-nav-2", collapsed ? "w-[72px]" : "w-[248px]")}>
      <div className="scrollbar-none flex min-h-0 flex-1 flex-col overflow-y-auto px-3.5 pt-5">
        <div className={cn("px-2 pb-[18px]", collapsed ? "flex flex-col items-center gap-1.5" : "flex items-center justify-between gap-2.5")}>
          <div className={cn("flex items-center gap-2.5 text-[15px] font-semibold tracking-[-0.01em] text-white", collapsed && "justify-center")}>
            {workspace?.logoUrl && !logoFailed ? (
              // eslint-disable-next-line @next/next/no-img-element -- workspace-uploaded logo, not an optimization target
              <img
                src={workspace.logoUrl}
                alt=""
                className="h-[30px] w-[30px] flex-none object-contain"
                onError={() => setLogoFailed(true)}
              />
            ) : (
              <KFlowLogo size={30} className="flex-none text-white" />
            )}
            {!collapsed && <span className="truncate">{workspace?.name ?? "KFlow"}</span>}
          </div>
          <button
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn(
              "flex h-7 w-7 flex-none items-center justify-center rounded-lg text-white/60 transition-colors hover:bg-white/10 hover:text-white",
              collapsed && "mx-auto",
            )}
          >
            {collapsed ? (
              <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="m4 12 4-4-4-4" /></svg>
            ) : (
              <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="m12 4-4 4 4 4" /></svg>
            )}
          </button>
        </div>

        <div>
          {NAV.map((group) => (
            <div key={group.label}>
              {!collapsed ? (
                <div className="px-2.5 pt-3.5 pb-1.5 text-[10.5px] font-semibold tracking-[0.09em] text-[#5e7396] uppercase">
                  {group.label}
                </div>
              ) : (
                <div className="mx-2.5 mt-3 mb-2 border-t border-white/10 first:mt-0" />
              )}
              {group.items.map((item) => {
                const on = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
                const count = item.badge ? counts[item.badge] : 0;
                return (
                  <Link
                    key={item.key}
                    href={item.href}
                    title={collapsed ? item.label : undefined}
                    className={cn(
                      "relative mb-px flex w-full items-center rounded-lg text-[13.5px] font-medium transition-colors",
                      collapsed ? "justify-center py-2.5" : "gap-[11px] px-2.5 py-2",
                      on
                        ? "bg-[#388bff]/15 text-white before:absolute before:top-2 before:-left-3.5 before:bottom-2 before:w-[3px] before:rounded-r-[3px] before:bg-[#4c9aff]"
                        : "text-nav-2 hover:bg-white/5 hover:text-white"
                    )}
                  >
                    <Icon name={item.icon as Parameters<typeof Icon>[0]["name"]} />
                    {!collapsed && <span>{item.label}</span>}
                    {!collapsed && item.badge && count > 0 ? (
                      <span
                        className={cn(
                          "ml-auto font-mono text-[11px] font-medium",
                          item.badge === "chats" ? "rounded-full bg-amber px-1.5 text-[#2b1a00]" : on ? "text-[#b7d3ff]" : "text-[#7f93b5]"
                        )}
                      >
                        {count}
                      </span>
                    ) : null}
                  </Link>
                );
              })}
            </div>
          ))}
        </div>

        <div className="mt-2.5 flex-1">
          {!collapsed ? (
            <div className="px-2.5 pt-3.5 pb-1.5 text-[10.5px] font-semibold tracking-[0.09em] text-[#5e7396] uppercase">
              Live now
            </div>
          ) : (
            <div className="mx-2.5 mt-3 mb-2 border-t border-white/10" />
          )}
          {live.length ? (
            live.map((item) => (
              <button
                key={item.k + item.id}
                onClick={() => goAndOpen(item.v, item.k, item.id)}
                title={collapsed ? `${item.id} · ${item.by === me ? "You" : item.by}` : undefined}
                className={cn(
                  "flex w-full items-start rounded-lg text-left text-xs hover:bg-white/5",
                  collapsed ? "justify-center py-2" : "gap-2.5 px-2.5 py-[7px]"
                )}
              >
                <span className={cn("h-[7px] w-[7px] flex-none rounded-full", item.by === me ? "bg-live" : "bg-amber", !collapsed && "mt-1.5")} />
                {!collapsed && (
                  <span>
                    <b className="block text-[12.5px] font-medium text-[#e6eefb]">{item.id}</b>
                    <span className="text-[#7f93b5]">
                      {item.by === me ? "You" : item.by} · {mAgo(item.at)}m
                    </span>
                  </span>
                )}
              </button>
            ))
          ) : (
            !collapsed && <div className="px-2.5 py-1.5 text-xs text-[#5e7396]">No one is working on anything</div>
          )}
        </div>
      </div>

      <div className={cn("flex-none border-t border-white/10 pt-3.5 pb-3", collapsed ? "px-2" : "px-3.5")}>
        <div
          className={cn("flex w-full items-center rounded-[10px] p-2 text-left", collapsed ? "justify-center" : "gap-2.5")}
          title={collapsed ? `${user?.name ?? me} · ${user?.role ?? self?.role ?? "Team"}` : undefined}
        >
          <span className="relative flex-none">
            <span
              className="grid h-8 w-8 place-items-center rounded-full text-xs font-semibold text-white"
              style={{ background: user?.hue ?? self?.hue ?? "#1e3a66" }}
            >
              {ini(user?.name ?? me)}
            </span>
            <span
              className={cn(
                "absolute -right-0.5 -bottom-0.5 h-2.5 w-2.5 rounded-full border-2 border-nav",
                available ? "bg-live" : "bg-amber"
              )}
            />
          </span>
          {!collapsed && (
            <>
              <span className="min-w-0">
                <b className="block truncate text-[13px] leading-tight font-medium text-white">{user?.name ?? me}</b>
                <small className="block truncate text-[11px] text-[#7f93b5]">{user?.role ?? self?.role ?? "Team"}</small>
              </span>
              <span
                className={cn(
                  "ml-auto flex-none rounded-full px-1.5 py-px text-[9.5px] font-semibold tracking-wide uppercase",
                  available ? "bg-live/15 text-live" : "bg-amber/15 text-amber"
                )}
              >
                {available ? "Active" : "Inactive"}
              </span>
            </>
          )}
        </div>
      </div>
    </aside>
  );
}

export function ToastHost() {
  const { toasts } = useKFlow();
  return (
    <div className="fixed right-5 bottom-5 z-[60] grid max-w-[360px] gap-2">
      {toasts.map((t) => (
        <div key={t.id} className="animate-[pop_.16s_ease-out] rounded-lg bg-nav px-3.5 py-[11px] text-[12.5px] text-white shadow-toast">
          {t.msg}
          {t.sub ? <small className="mt-0.5 block text-[11.5px] text-nav-2">{t.sub}</small> : null}
        </div>
      ))}
    </div>
  );
}

function SelfStatus() {
  const { user, refresh } = useAuth();
  const { toast } = useKFlow();
  const [busy, setBusy] = useState(false);

  if (!user) return null;
  const available = user.available ?? true;
  const userId = user.id;

  async function toggle() {
    if (busy) return;
    setBusy(true);
    try {
      const response = await fetch(`/api/admin/team/${userId}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ available: !available }),
      });
      if (!response.ok) {
        toast("Could not change your availability", "Try again in a moment.");
        return;
      }
      await refresh(); // /me now carries the new presence
      toast(
        available ? "You're inactive" : "You're active",
        available ? "Escalations will skip you until you switch back." : "Back in the routing pool"
      );
    } catch {
      toast("Could not reach the KFlow API.", undefined);
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      onClick={() => void toggle()}
      disabled={busy}
      title={available ? "You're in the routing pool — click to go inactive" : "You're skipped by escalation — click to go active"}
      className={cn(
        "flex h-7 items-center gap-1.5 rounded-full border px-2.5 text-[11.5px] font-medium shadow-sm transition-colors",
        available ? "border-line bg-card text-ink-2 hover:border-line-2" : "border-warn/40 bg-warn-bg text-warn"
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", available ? "bg-success" : "bg-amber")} />
      {available ? "Active" : "Inactive"}
    </button>
  );
}

function ProfileMenu() {
  const router = useRouter();
  const { user, signOut } = useAuth();
  const { data, me } = useKFlow();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]);

  const member = data.team.find((m) => m.name === me);

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        aria-label="Account menu"
        aria-expanded={open}
        className={cn(
          "grid h-7 w-7 place-items-center rounded-full border bg-card text-[10.5px] font-semibold shadow-sm transition-colors",
          open ? "border-brand ring-2 ring-brand-bg" : "border-line hover:border-line-2"
        )}
      >
        <span style={{ color: user?.hue ?? member?.hue ?? "#42526E" }}>{ini(user?.name ?? me)}</span>
      </button>

      {open ? (
        <div className="absolute top-[calc(100%+8px)] right-0 w-[244px] animate-[pop_.12s_ease-out] overflow-hidden rounded-xl border border-line bg-card shadow-modal">
          <div className="flex items-center gap-2.5 px-3.5 py-3">
            <span className="grid h-8 w-8 flex-none place-items-center rounded-full text-[11px] font-semibold text-white" style={{ background: user?.hue ?? member?.hue ?? "#42526E" }}>
              {ini(user?.name ?? me)}
            </span>
            <span className="min-w-0">
              <b className="block truncate text-[13px] font-semibold">{user?.name ?? me}</b>
              <small className="block text-[11.5px] text-mute">{user?.role ?? member?.role ?? "Team"}</small>
            </span>
            {user ? <span className="ml-auto rounded-full bg-success-bg px-1.5 py-px text-[9px] font-semibold tracking-wide text-success uppercase">Signed in</span> : null}
          </div>

          <div className="border-t border-line px-3.5 py-2.5">
            {user ? (
              <span className="block truncate font-mono text-[11.5px] text-mute" title={user.email}>{user.email}</span>
            ) : (
              <span className="text-[11.5px] text-mute">Not signed in — admin pages are locked.</span>
            )}
          </div>

          <div className="border-t border-line p-1.5">
            {user ? (
              <button
                onClick={async () => {
                  setOpen(false);
                  await signOut();
                  router.push("/login");
                }}
                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-[12.5px] font-medium text-ink-2 hover:bg-col"
              >
                <Icon name="lock" size={12} />
                Sign out
              </button>
            ) : (
              <Link
                href="/login"
                onClick={() => setOpen(false)}
                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-[12.5px] font-medium text-ink-2 hover:bg-col"
              >
                <Icon name="lock" size={12} />
                Sign in
              </Link>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <>
      <div className="flex h-full w-full">
        <Sidebar />
        <main className="h-screen min-w-0 flex-1 overflow-auto">
          <div className="fixed top-[14px] right-6 z-30 flex items-center gap-2">
            <SelfStatus />
            <ProfileMenu />
          </div>
          {children}
        </main>
      </div>
      <ToastHost />
      <CallHost />
    </>
  );
}
