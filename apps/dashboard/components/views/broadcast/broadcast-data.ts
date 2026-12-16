import type { Contact, Tag } from "@/lib/types";
import type { BroadcastMode } from "@/lib/broadcast-payload";

export type MergeMode = BroadcastMode;

export const MODE_HINT: Record<MergeMode, string> = {
  union: "Everyone who has at least one picked tag, kept once by contact.",
  intersect: "Only people who have every picked tag.",
};

/** A tag plus the contacts carrying it — the broadcast-side view of tag management. */
export interface TagPool {
  tag: Tag;
  contacts: Contact[];
  count: number;
}

/** A resolved recipient and the picked tag pools that matched them. */
export interface AudienceRecipient {
  contact: Contact;
  pools: Tag[];
}

/** Build tag pools from the real catalog + contacts, highest member count first. */
export function buildTagPools(tags: Tag[], contacts: Contact[]): TagPool[] {
  const byTag = new Map<string, Contact[]>();
  for (const tag of tags) byTag.set(tag.id, []);

  for (const contact of contacts) {
    for (const tag of contact.tags) {
      const members = byTag.get(tag.id);
      if (members) members.push(contact);
    }
  }

  return tags
    .map((tag) => {
      const members = byTag.get(tag.id) ?? [];
      return { tag, contacts: members, count: members.length };
    })
    .sort((a, b) => b.count - a.count || a.tag.name.localeCompare(b.tag.name) || a.tag.id.localeCompare(b.tag.id));
}

/** Resolve the unique recipient list for the picked tags using union/intersect semantics. */
export function resolveRecipients(pools: TagPool[], selectedTagIds: string[], mode: MergeMode): AudienceRecipient[] {
  if (selectedTagIds.length === 0) return [];
  const selectedSet = new Set(selectedTagIds);
  const picked = pools.filter((pool) => selectedSet.has(pool.tag.id));
  if (picked.length === 0) return [];

  if (mode === "intersect") {
    if (picked.length === 1) {
      const pool = picked[0];
      return pool.contacts.map((contact) => ({ contact, pools: [pool.tag] }));
    }
    const required = picked.slice(1).map((pool) => new Set(pool.contacts.map((contact) => contact.id)));
    return picked[0].contacts
      .filter((contact) => required.every((ids) => ids.has(contact.id)))
      .map((contact) => ({
        contact,
        pools: picked
          .filter((pool) => pool.contacts.some((member) => member.id === contact.id))
          .map((pool) => pool.tag),
      }));
  }

  // Union: dedupe by contact id while keeping the picked tag order for labels.
  const byContactId = new Map<string, AudienceRecipient>();
  for (const pool of picked) {
    for (const contact of pool.contacts) {
      const existing = byContactId.get(contact.id);
      if (existing) {
        existing.pools.push(pool.tag);
      } else {
        byContactId.set(contact.id, { contact, pools: [pool.tag] });
      }
    }
  }
  return [...byContactId.values()];
}

export function matchesRecipientSearch(recipient: AudienceRecipient, query: string): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  const contact = recipient.contact;
  return (
    contact.name.toLowerCase().includes(needle) ||
    contact.phone.toLowerCase().includes(needle) ||
    (contact.email ?? "").toLowerCase().includes(needle) ||
    recipient.pools.some((tag) => tag.name.toLowerCase().includes(needle))
  );
}
