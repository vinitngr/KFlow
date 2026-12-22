import { apiErrorMessage } from "@/lib/api-error";
import type { BroadcastPayload } from "@/lib/broadcast-payload";

export interface BroadcastTemplateField {
  key: string;
  label: string;
  placeholder: string;
  required: boolean;
  multiline: boolean;
}

export interface BroadcastTemplate {
  name: string;
  label: string;
  description: string;
  kind: "body" | "course_launch";
  headerImage: boolean;
  fields: BroadcastTemplateField[];
}

export interface BroadcastTemplateVariable {
  key: string;
  label: string;
  example: string;
}

export interface BroadcastTemplatesResponse {
  templates: BroadcastTemplate[];
  variables: BroadcastTemplateVariable[];
}

export interface BroadcastSendResult {
  contactId: string;
  phone: string;
  name: string;
  status: "accepted" | "failed" | "skipped";
  detail: string;
}

export interface BroadcastSendResponse {
  templateName: string;
  audienceCount: number;
  accepted: number;
  failed: number;
  skipped: number;
  results: BroadcastSendResult[];
}

export interface WhatsAppTemplate {
  templateId: string;
  name: string;
  language: string;
  status: string;
  category: string;
  components: Array<Record<string, unknown>>;
  syncedAt: string | null;
}

export interface WhatsAppTemplatesResponse {
  templates: WhatsAppTemplate[];
  syncedAt: string | null;
  count: number;
}

export async function getWhatsAppTemplates(): Promise<WhatsAppTemplatesResponse> {
  const response = await fetch("/api/admin/broadcast/templates/whatsapp", { cache: "no-store" });
  if (!response.ok) throw new Error(await apiErrorMessage(response, "Could not load templates"));
  return (await response.json()) as WhatsAppTemplatesResponse;
}

export async function syncWhatsAppTemplates(): Promise<WhatsAppTemplatesResponse & { synced: number }> {
  const response = await fetch("/api/admin/broadcast/templates/sync", { method: "POST" });
  if (!response.ok) throw new Error(await apiErrorMessage(response, "Could not sync templates"));
  return (await response.json()) as WhatsAppTemplatesResponse & { synced: number };
}

export async function getBroadcastTemplates(): Promise<BroadcastTemplatesResponse> {
  const response = await fetch("/api/admin/broadcast/templates", { cache: "no-store" });
  if (!response.ok) throw new Error(await apiErrorMessage(response, "Could not load templates"));
  return (await response.json()) as BroadcastTemplatesResponse;
}

export async function sendBroadcast(payload: BroadcastPayload & { idempotencyKey: string }): Promise<BroadcastSendResponse> {
  const response = await fetch("/api/admin/broadcast/send", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(await apiErrorMessage(response, "Could not send broadcast"));
  return (await response.json()) as BroadcastSendResponse;
}
