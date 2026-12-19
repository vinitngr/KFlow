"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useNotificationSound } from "@/hooks/use-notification-sound";

export interface MemberNotification {
  id: number;
  kind: string;
  title: string;
  body: string;
  targetUrl: string | null;
  subjectId: string | null;
  createdAt: string;
  readAt: string | null;
  /** Escalation lifecycle for the linked chat (null on non-escalation notifications). */
  escalationStatus: string | null;
  canResolve: boolean;
}

let alertContext: AudioContext | null = null;

function getAlertContext() {
  if (typeof window === "undefined") return null;
  const AudioContextClass = window.AudioContext || (window as typeof window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AudioContextClass) return null;
  alertContext ??= new AudioContextClass();
  return alertContext;
}

function unlockAlertAudio() {
  const context = getAlertContext();
  if (context?.state === "suspended") void context.resume();
}

function playAlert() {
  try {
    const context = getAlertContext();
    if (!context || context.state === "suspended") return;
    const now = context.currentTime;
    for (const [frequency, start] of [[880, 0], [1175, 0.09]] as const) {
      const tone = context.createOscillator();
      const volume = context.createGain();
      tone.type = "sine";
      tone.frequency.setValueAtTime(frequency, now + start);
      volume.gain.setValueAtTime(0.0001, now + start);
      volume.gain.exponentialRampToValueAtTime(0.09, now + start + 0.015);
      volume.gain.exponentialRampToValueAtTime(0.0001, now + start + 0.18);
      tone.connect(volume).connect(context.destination);
      tone.start(now + start);
      tone.stop(now + start + 0.2);
    }
  } catch {
    // Browsers can block audio before a user gesture; the visual alert still arrives.
  }
}

export function useNotifications() {
  const { user } = useAuth();
  const [items, setItems] = useState<MemberNotification[]>([]);
  const { enabled: sound } = useNotificationSound();

  useEffect(() => {
    const events = ["pointerdown", "keydown", "touchstart"] as const;
    for (const event of events) window.addEventListener(event, unlockAlertAudio, { passive: true });
    return () => {
      for (const event of events) window.removeEventListener(event, unlockAlertAudio);
    };
  }, []);

  useEffect(() => {
    if (!user) { setItems([]); return; }
    let active = true;
    let stream: EventSource | null = null;
    let poll: number | null = null;
    let cursor = 0;
    let initialLoaded = false;

    const addIncoming = (incoming: MemberNotification[], playSound: boolean) => {
      const fresh = incoming.filter((item) => item.id > cursor);
      if (fresh.length === 0) return;
      cursor = Math.max(cursor, ...fresh.map((item) => item.id));
      setItems((prev) => {
        const merged = [...fresh, ...prev].filter((item, index, all) => all.findIndex((other) => other.id === item.id) === index);
        return merged.slice(0, 50);
      });
      if (playSound && sound) fresh.forEach(() => playAlert());
    };

    const pollNotifications = () => {
      void fetch(`/api/admin/notifications?after=${cursor}&_=${Date.now()}`, { cache: "no-store" })
        .then((response) => response.ok ? response.json() : null)
        .then((body) => {
          if (!active || !body) return;
          const incoming = (body.notifications ?? []) as MemberNotification[];
          if (!initialLoaded) {
            initialLoaded = true;
            cursor = Math.max(0, ...incoming.map((item) => item.id));
            setItems(incoming);
            return;
          }
          addIncoming(incoming, true);
        })
        .catch(() => undefined);
    };

    pollNotifications();
    poll = window.setInterval(pollNotifications, 2500);
    void fetch(`/api/admin/notifications?_=${Date.now()}`, { cache: "no-store" }).then((r) => r.json()).then((inbox) => {
      if (!active) return;
      const initial = (inbox.notifications ?? []) as MemberNotification[];
      initialLoaded = true;
      setItems(initial);
      cursor = Math.max(0, ...initial.map((item) => item.id));
      stream = new EventSource(`/api/admin/notifications/stream?after=${cursor}`, { withCredentials: true });
      stream.onmessage = (event) => {
        try {
          addIncoming([JSON.parse(event.data) as MemberNotification], true);
        } catch {
          // Ignore malformed keepalive data and let the polling fallback recover.
        }
      };
    }).catch(() => undefined);
    return () => {
      active = false;
      stream?.close();
      if (poll !== null) window.clearInterval(poll);
    };
  }, [user?.id, sound]);

  async function read(item: MemberNotification) {
    const response = await fetch(`/api/admin/notifications/${item.id}/read`, { method: "POST" });
    if (!response.ok) return;
    const body = (await response.json()) as { notification?: MemberNotification };
    const updated = body.notification ?? { ...item, readAt: new Date().toISOString() };
    setItems((prev) => prev.map((row) => (row.id === item.id ? updated : row)));
  }

  async function pickUp(item: MemberNotification): Promise<boolean> {
    if (!item.subjectId) return false;
    const response = await fetch(`/api/admin/escalations/${item.subjectId}/pickup`, { method: "POST" });
    // Reading back the notification picks up the new status (picked_up).
    if (response.ok) await read(item);
    return response.ok;
  }

  async function resolve(item: MemberNotification): Promise<boolean> {
    if (!item.subjectId) return false;
    const response = await fetch(`/api/admin/escalations/${item.subjectId}/resolve`, { method: "POST" });
    // Resolving also marks the notification read and frees the member's load.
    if (response.ok) await read(item);
    return response.ok;
  }

  return { items, unread: items.filter((item) => !item.readAt).length, sound, read, pickUp, resolve };
}
