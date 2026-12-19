"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/use-auth";

export interface MemberNotification {
  id: number;
  kind: string;
  title: string;
  body: string;
  targetUrl: string | null;
  subjectId: string | null;
  createdAt: string;
  readAt: string | null;
}

function playAlert() {
  try {
    const context = new AudioContext();
    const tone = context.createOscillator();
    const volume = context.createGain();
    tone.type = "sine";
    tone.frequency.value = 740;
    volume.gain.setValueAtTime(0.0001, context.currentTime);
    volume.gain.exponentialRampToValueAtTime(0.12, context.currentTime + 0.03);
    volume.gain.exponentialRampToValueAtTime(0.0001, context.currentTime + 0.28);
    tone.connect(volume).connect(context.destination);
    tone.start();
    tone.stop(context.currentTime + 0.3);
    tone.onended = () => { void context.close(); };
  } catch {
    // Browsers can block audio before a user gesture; the visual alert still arrives.
  }
}

export function useNotifications() {
  const { user } = useAuth();
  const [items, setItems] = useState<MemberNotification[]>([]);
  const [sound, setSound] = useState(true);

  useEffect(() => {
    if (!user) { setItems([]); return; }
    let active = true;
    let stream: EventSource | null = null;
    void Promise.all([
      fetch("/api/admin/notifications", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/admin/escalation-settings", { cache: "no-store" }).then((r) => r.json()),
    ]).then(([inbox, policy]) => {
      if (!active) return;
      const initial = (inbox.notifications ?? []) as MemberNotification[];
      setItems(initial);
      setSound(policy.playSound !== false);
      const lastId = Math.max(0, ...initial.map((item) => item.id));
      stream = new EventSource(`/api/admin/notifications/stream?after=${lastId}`);
      stream.onmessage = (event) => {
        const item = JSON.parse(event.data) as MemberNotification;
        setItems((prev) => prev.some((old) => old.id === item.id) ? prev : [item, ...prev].slice(0, 50));
        if (policy.playSound !== false) playAlert();
      };
    }).catch(() => undefined);
    return () => { active = false; stream?.close(); };
  }, [user?.id]);

  async function read(item: MemberNotification) {
    const response = await fetch(`/api/admin/notifications/${item.id}/read`, { method: "POST" });
    if (response.ok) setItems((prev) => prev.map((row) => row.id === item.id ? { ...row, readAt: new Date().toISOString() } : row));
  }

  async function pickUp(item: MemberNotification): Promise<boolean> {
    if (!item.subjectId) return false;
    const response = await fetch(`/api/admin/escalations/${item.subjectId}/pickup`, { method: "POST" });
    if (response.ok) await read(item);
    return response.ok;
  }

  return { items, unread: items.filter((item) => !item.readAt).length, sound, read, pickUp };
}
