"use client";

import { createContext, useContext, useEffect, useState } from "react";

type ContactPrivacy = { phone: boolean; email: boolean };
const ContactPrivacyContext = createContext<ContactPrivacy>({ phone: true, email: true });

export function ContactPrivacyProvider({ children }: { children: React.ReactNode }) {
  const [mask, setMask] = useState<ContactPrivacy>({ phone: true, email: true });

  useEffect(() => {
    let live = true;
    void fetch("/api/admin/settings", { cache: "no-store" })
      .then((response) => response.ok ? response.json() : null)
      .then((body) => {
        if (live && body?.settings) setMask({
          phone: body.settings.maskPhoneNumbers !== false,
          email: body.settings.maskEmailAddresses !== false,
        });
      })
      .catch(() => {});
    const onChange = (event: Event) => setMask((event as CustomEvent<ContactPrivacy>).detail);
    window.addEventListener("kflow:contact-privacy", onChange);
    return () => { live = false; window.removeEventListener("kflow:contact-privacy", onChange); };
  }, []);

  return <ContactPrivacyContext.Provider value={mask}>{children}</ContactPrivacyContext.Provider>;
}

export function contactDisplay(value: string, kind: "phone" | "email", mask: boolean): string {
  if (!mask) return value;
  if (kind === "email") {
    const at = value.indexOf("@");
    if (at < 0) return value;
    const local = value.slice(0, at);
    if (local.length <= 3) return `${local.slice(0, 1)}••@${value.slice(at + 1)}`;
    return `${local.slice(0, 2)}•••${local.slice(-1)}@${value.slice(at + 1)}`;
  }
  const digits = [...value].filter((char) => /\d/.test(char)).length;
  if (digits <= 7) return value;
  const numbers = value.replace(/\D/g, "");
  const prefix = value.trimStart().startsWith("+") ? "+" : "";
  return `${prefix}${numbers.slice(0, 3)} ••• ${numbers.slice(-4)}`;
}

export function ContactDetail({ value, kind }: { value: string | null | undefined; kind: "phone" | "email" }) {
  const mask = useContext(ContactPrivacyContext)[kind];
  if (!value) return null;
  if (!mask) return <>{value}</>;
  return (
    <span className="group/contact inline-grid max-w-full cursor-help align-baseline outline-none focus-visible:rounded-sm focus-visible:ring-2 focus-visible:ring-brand" tabIndex={0} aria-label={`${kind}: ${value}`}>
      <span aria-hidden="true" className="col-start-1 row-start-1 truncate opacity-100 transition-opacity duration-150 group-hover/contact:opacity-0 group-focus/contact:opacity-0">{contactDisplay(value, kind, true)}</span>
      <span aria-hidden="true" className="col-start-1 row-start-1 truncate opacity-0 transition-opacity duration-150 group-hover/contact:opacity-100 group-focus/contact:opacity-100">{value}</span>
    </span>
  );
}
