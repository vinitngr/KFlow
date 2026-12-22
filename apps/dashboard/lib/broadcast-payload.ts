/**
 * Wire payload for the bulk broadcast API (frontend draft; backend endpoint
 * lands next). The server resolves the audience from tags + mode, then removes
 * anything listed under `ignore` so unchecked contacts are never messaged.
 */

export type BroadcastMode = "union" | "intersect";

export type BroadcastMessageKind = "template" | "text";

export interface BroadcastMessagePayload {
  /** Approved template when outside WhatsApp's 24h window; free-form text inside it. */
  kind: BroadcastMessageKind;
  templateName: string | null;
  templateVariables: Record<string, string>;
  text: string | null;
  /** Server checks each contact's last inbound message before choosing the send path. */
  enforce24hWindow: boolean;
}

export interface BroadcastAudiencePayload {
  mode: BroadcastMode;
  /** Tags whose contacts form the audience. */
  tagIds: string[];
  /** Unchecked recipients: excluded by id and phone so either key can be matched. */
  ignore: {
    contactIds: string[];
    phones: string[];
  };
}

export interface BroadcastPayload {
  audience: BroadcastAudiencePayload;
  /** Null until the composer lands; the audience can still be previewed and validated. */
  message: BroadcastMessagePayload | null;
  /** Added at send time so retries don't duplicate a broadcast. */
  idempotencyKey?: string;
}

export interface BroadcastPayloadInput {
  mode: BroadcastMode;
  tagIds: string[];
  ignoredContacts: { id: string; phone: string }[];
  message?: BroadcastMessagePayload | null;
  idempotencyKey?: string;
}

export function buildBroadcastPayload({
  mode,
  tagIds,
  ignoredContacts,
  message = null,
  idempotencyKey,
}: BroadcastPayloadInput): BroadcastPayload {
  const contactIds: string[] = [];
  const phones: string[] = [];
  const seenIds = new Set<string>();
  const seenPhones = new Set<string>();

  for (const contact of ignoredContacts) {
    if (!seenIds.has(contact.id)) {
      seenIds.add(contact.id);
      contactIds.push(contact.id);
    }
    if (contact.phone && !seenPhones.has(contact.phone)) {
      seenPhones.add(contact.phone);
      phones.push(contact.phone);
    }
  }

  const payload: BroadcastPayload = {
    audience: {
      mode,
      tagIds: [...tagIds],
      ignore: { contactIds, phones },
    },
    message,
  };
  if (idempotencyKey) payload.idempotencyKey = idempotencyKey;
  return payload;
}
