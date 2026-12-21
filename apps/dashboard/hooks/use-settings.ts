"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiErrorMessage } from "@/lib/api-error";
import type { AdminSettingsDoc, ServerInfo } from "@/lib/types";

/** Editable sections of the settings document; each maps to one Save bar. */
export type SettingsSection =
  | "general"
  | "email"
  | "refundPolicy"
  | "enrollmentPolicy"
  | "paymentPolicy"
  | "paymentGateway"
  | "demoPolicy"
  | "notifications"
  | "escalation"
  | "activityLogging";

interface SettingsResponse {
  ok: boolean;
  settings: AdminSettingsDoc;
  server: ServerInfo;
  updatedAt: string | null;
  updatedByName: string | null;
}

/** The part of the doc a section owns — used for dirty checks and patches. */
function sliceOf(doc: AdminSettingsDoc, section: SettingsSection): object {
  switch (section) {
    case "general":
      return { workspaceName: doc.workspaceName, supportEmail: doc.supportEmail, tags: doc.tags, maskPhoneNumbers: doc.maskPhoneNumbers, maskEmailAddresses: doc.maskEmailAddresses };
    case "email":
      return doc.email;
    case "refundPolicy":
      return doc.refundPolicy;
    case "enrollmentPolicy":
      return doc.enrollmentPolicy;
    case "paymentPolicy":
      return doc.paymentPolicy;
    case "paymentGateway":
      return {
        provider: doc.paymentGateway.provider,
        razorpayKeyId: doc.paymentGateway.razorpayKeyId,
        razorpayKeySecret: doc.paymentGateway.razorpayKeySecret,
        razorpayWebhookSecret: doc.paymentGateway.razorpayWebhookSecret,
      };
    case "demoPolicy":
      return doc.demoPolicy;
    case "notifications":
      return doc.notifications;
    case "escalation":
      return doc.escalation;
    case "activityLogging":
      return doc.activityLogging;
  }
}

/** Wire shape of the gateway section when saving: secrets only if typed. */
function gatewayPayload(gateway: AdminSettingsDoc["paymentGateway"]): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    provider: gateway.provider,
    razorpayKeyId: gateway.razorpayKeyId.trim(),
  };
  if (gateway.razorpayKeySecret) payload.razorpayKeySecret = gateway.razorpayKeySecret;
  if (gateway.razorpayWebhookSecret) payload.razorpayWebhookSecret = gateway.razorpayWebhookSecret;
  return payload;
}

/** Empty string means "unset" on the wire; gateway secrets are never echoed. */
function normalize(doc: AdminSettingsDoc): AdminSettingsDoc {
  const gateway = doc.paymentGateway;
  return {
    ...doc,
    workspaceName: doc.workspaceName.trim() || doc.workspaceName,
    supportEmail: doc.supportEmail?.trim() ? doc.supportEmail.trim() : null,
    email: { ...doc.email, brevoApiKey: "" },
    paymentGateway: {
      provider: gateway?.provider ?? "none",
      razorpayKeyId: gateway?.razorpayKeyId ?? "",
      razorpayKeySecret: "",
      razorpayWebhookSecret: "",
      razorpayKeySecretConfigured: Boolean(gateway?.razorpayKeySecretConfigured),
      razorpayWebhookSecretConfigured: Boolean(gateway?.razorpayWebhookSecretConfigured),
    },
  };
}

export function useSettings() {
  const [doc, setDoc] = useState<AdminSettingsDoc | null>(null);
  const [server, setServer] = useState<ServerInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingSection, setSavingSection] = useState<SettingsSection | null>(null);
  const savedRef = useRef<AdminSettingsDoc | null>(null);

  const load = useCallback(async () => {
    try {
      const response = await fetch("/api/admin/settings", { cache: "no-store" });
      if (!response.ok) {
        setError(await apiErrorMessage(response, "Could not load settings."));
        setDoc(null);
        return;
      }
      const body = (await response.json()) as SettingsResponse;
      setDoc(normalize(body.settings));
      savedRef.current = normalize(body.settings);
      setServer(body.server);
      setError(null);
    } catch {
      setError("Could not reach the KFlow API. Make sure the API server is running.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const update = useCallback(
    <K extends keyof AdminSettingsDoc>(key: K, value: AdminSettingsDoc[K]) => {
      setDoc((prev) => (prev ? { ...prev, [key]: value } : prev));
    },
    []
  );

  const dirty = useCallback(
    (section: SettingsSection) => {
      if (!doc || !savedRef.current) return false;
      return JSON.stringify(sliceOf(doc, section)) !== JSON.stringify(sliceOf(savedRef.current, section));
    },
    [doc]
  );

  const save = useCallback(
    async (section: SettingsSection): Promise<boolean> => {
      if (!doc) return false;
      const normalized = normalize(doc);
      const payload: Record<string, unknown> =
        section === "general"
          ? { workspaceName: normalized.workspaceName, supportEmail: normalized.supportEmail, tags: normalized.tags, maskPhoneNumbers: normalized.maskPhoneNumbers, maskEmailAddresses: normalized.maskEmailAddresses }
          // The gateway secrets live on the raw doc; normalize() blanks them
          // for display, so read them before that to actually send them.
          : section === "paymentGateway"
            ? { paymentGateway: gatewayPayload(doc.paymentGateway) }
            : section === "email"
              ? { email: { provider: doc.email.provider, fromName: doc.email.fromName, fromAddress: doc.email.fromAddress,
                  ...(doc.email.brevoApiKey?.trim() ? { brevoApiKey: doc.email.brevoApiKey.trim() } : {}) } }
              : { [section]: normalized[section] };

      setSavingSection(section);
      try {
        const response = await fetch("/api/admin/settings", {
          method: "PATCH",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!response.ok) {
          setError(await apiErrorMessage(response, "Could not save settings."));
          return false;
        }
        const body = (await response.json()) as SettingsResponse;
        setDoc(normalize(body.settings));
        savedRef.current = normalize(body.settings);
        window.dispatchEvent(new CustomEvent("kflow:contact-privacy", { detail: { phone: body.settings.maskPhoneNumbers, email: body.settings.maskEmailAddresses } }));
        setServer(body.server);
        setError(null);
        return true;
      } catch {
        setError("Could not reach the KFlow API. Make sure the API server is running.");
        return false;
      } finally {
        setSavingSection(null);
      }
    },
    [doc]
  );

  const discard = useCallback((section: SettingsSection) => {
    setDoc((prev) => {
      if (!prev || !savedRef.current) return prev;
      switch (section) {
        case "general":
          return {
            ...prev,
            workspaceName: savedRef.current.workspaceName,
            supportEmail: savedRef.current.supportEmail,
            tags: savedRef.current.tags,
            maskPhoneNumbers: savedRef.current.maskPhoneNumbers,
            maskEmailAddresses: savedRef.current.maskEmailAddresses,
          };
        case "email":
          return { ...prev, email: savedRef.current.email };
        case "refundPolicy":
          return { ...prev, refundPolicy: savedRef.current.refundPolicy };
        case "enrollmentPolicy":
          return { ...prev, enrollmentPolicy: savedRef.current.enrollmentPolicy };
        case "paymentPolicy":
          return { ...prev, paymentPolicy: savedRef.current.paymentPolicy };
        case "paymentGateway":
          return { ...prev, paymentGateway: savedRef.current.paymentGateway };
        case "demoPolicy":
          return { ...prev, demoPolicy: savedRef.current.demoPolicy };
        case "notifications":
          return { ...prev, notifications: savedRef.current.notifications };
        case "escalation":
          return { ...prev, escalation: savedRef.current.escalation };
        case "activityLogging":
          return { ...prev, activityLogging: savedRef.current.activityLogging };
      }
    });
  }, []);

  return { doc, server, loading, error, savingSection, update, dirty, save, discard, reload: load };
}
