"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/hooks/use-auth";

const CHANGE_EVENT = "kflow-notification-sound-changed";

export function useNotificationSound() {
  const { user } = useAuth();
  const [enabled, setEnabledState] = useState(true);
  const key = user ? `kflow.notification-sound.${user.id}` : null;

  useEffect(() => {
    if (!key) return;
    const read = () => setEnabledState(localStorage.getItem(key) !== "off");
    read();
    window.addEventListener("storage", read);
    window.addEventListener(CHANGE_EVENT, read);
    return () => {
      window.removeEventListener("storage", read);
      window.removeEventListener(CHANGE_EVENT, read);
    };
  }, [key]);

  const setEnabled = useCallback((value: boolean) => {
    if (!key) return;
    localStorage.setItem(key, value ? "on" : "off");
    setEnabledState(value);
    window.dispatchEvent(new Event(CHANGE_EVENT));
  }, [key]);

  return { enabled, setEnabled };
}
