/**
 * Tag + contact admin API client (session cookie auth through the dashboard proxy).
 *
 * Mirrors `apps/api/src/kflow_api/schemas/tags.py` and the tag metadata on
 * `schemas/contacts.py`. Mutations are admin-only server-side; errors carry the
 * API's message so a toast can show it verbatim.
 */

import { apiErrorMessage } from "./api-error";
import type { Contact, ContactEnrollmentRef, ContactSyncSummary, Tag } from "./types";

const BASE = "/api/admin";

interface ApiTag {
  id: string;
  name: string;
  slug: string;
  type: string;
  kippsTagId: string | null;
  createdAt: string;
}

interface ApiContact {
  id: string;
  name: string;
  phone: string;
  email: string | null;
  source: string;
  createdAt: string;
  enrollments: ContactEnrollmentRef[];
  tags: ApiTag[];
  kippsContactId: string | null;
  kippsSyncedAt: string | null;
}

function toTag(tag: ApiTag): Tag {
  return {
    id: tag.id,
    name: tag.name,
    slug: tag.slug,
    type: tag.type,
    kippsTagId: tag.kippsTagId ?? null,
    createdAt: tag.createdAt,
  };
}

function toContact(contact: ApiContact): Contact {
  return {
    id: contact.id,
    name: contact.name,
    phone: contact.phone,
    email: contact.email ?? null,
    source: contact.source,
    createdAt: contact.createdAt,
    enrollments: contact.enrollments ?? [],
    tags: (contact.tags ?? []).map(toTag),
    kippsContactId: contact.kippsContactId ?? null,
    kippsSyncedAt: contact.kippsSyncedAt ?? null,
  };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, "The tag API rejected the request."));
  }
  return (await response.json()) as T;
}

export async function listTags(): Promise<Tag[]> {
  const body = await request<{ tags: ApiTag[] }>("/tags");
  return body.tags.map(toTag);
}

export async function createTag(name: string, slug?: string): Promise<Tag> {
  const payload: { name: string; slug?: string } = { name };
  if (slug?.trim()) payload.slug = slug.trim();
  const body = await request<{ tag: ApiTag }>("/tags", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return toTag(body.tag);
}

export async function deleteTag(tagId: string): Promise<string> {
  const body = await request<{ removedId: string }>(`/tags/${tagId}`, { method: "DELETE" });
  return body.removedId;
}

export async function listContacts(search = ""): Promise<{ contacts: Contact[]; total: number }> {
  const params = new URLSearchParams({ limit: "100" });
  if (search.trim()) params.set("search", search.trim());
  const body = await request<{ contacts: ApiContact[]; total: number }>(`/contacts?${params}`);
  return { contacts: body.contacts.map(toContact), total: body.total };
}

/** Fetch every contact page-by-page. Used by audience building where tag counts must be complete. */
export async function listAllContacts(): Promise<{ contacts: Contact[]; total: number }> {
  const pageSize = 200;
  const contacts: Contact[] = [];
  let offset = 0;
  let total = 0;
  while (true) {
    const params = new URLSearchParams({ limit: String(pageSize), offset: String(offset) });
    const body = await request<{ contacts: ApiContact[]; total: number }>(`/contacts?${params}`);
    total = body.total;
    contacts.push(...body.contacts.map(toContact));
    offset += body.contacts.length;
    if (body.contacts.length === 0 || offset >= total) break;
  }
  return { contacts, total };
}

export async function assignContactTag(contactId: string, tagId: string): Promise<Contact> {
  const body = await request<{ contact: ApiContact }>(`/contacts/${contactId}/tags`, {
    method: "POST",
    body: JSON.stringify({ tagId }),
  });
  return toContact(body.contact);
}

export async function removeContactTag(contactId: string, tagId: string): Promise<Contact> {
  const body = await request<{ contact: ApiContact }>(
    `/contacts/${contactId}/tags/${tagId}`,
    { method: "DELETE" },
  );
  return toContact(body.contact);
}

export async function syncContacts(): Promise<ContactSyncSummary> {
  const body = await request<{ summary: ContactSyncSummary }>("/contacts/sync", {
    method: "POST",
  });
  return body.summary;
}

export async function syncContact(contactId: string): Promise<ContactSyncSummary> {
  const body = await request<{ summary: ContactSyncSummary }>(
    `/contacts/${encodeURIComponent(contactId)}/sync`,
    { method: "POST" },
  );
  return body.summary;
}
