"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  assignContactTag as assignContactTagApi,
  createTag as createTagApi,
  deleteTag as deleteTagApi,
  listAllContacts,
  listContacts,
  listTags,
  removeContactTag as removeContactTagApi,
  syncContact as syncContactApi,
  syncContacts as syncContactsApi,
} from "@/lib/tags-api";
import type { Contact, ContactSyncSummary, Tag } from "@/lib/types";

/** Data hook for the real tags + contacts admin API. */
export function useTags(options: { allContacts?: boolean } = {}) {
  const { allContacts = false } = options;
  const [tags, setTags] = useState<Tag[]>([]);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const lastSearch = useRef("");

  const loadTags = useCallback(async () => {
    setTags(await listTags());
  }, []);

  const loadContacts = useCallback(
    async (search = lastSearch.current) => {
      lastSearch.current = search;
      const body = allContacts && !search.trim() ? await listAllContacts() : await listContacts(search);
      setContacts(body.contacts);
      setTotal(body.total);
    },
    [allContacts]
  );

  const load = useCallback(async () => {
    try {
      await Promise.all([loadTags(), loadContacts("")]);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error && err.message
          ? err.message
          : "Could not load tags. Make sure the KFlow API is running."
      );
    } finally {
      setLoading(false);
    }
  }, [loadTags, loadContacts]);

  useEffect(() => {
    // Initial data load; state updates happen asynchronously after fetch.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const refresh = useCallback(async () => {
    await Promise.all([loadTags(), loadContacts()]);
  }, [loadTags, loadContacts]);

  const createTag = useCallback(async (name: string): Promise<Tag> => {
    const tag = await createTagApi(name);
    setTags((prev) => [...prev, tag].sort((a, b) => a.name.localeCompare(b.name)));
    return tag;
  }, []);

  const deleteTag = useCallback(async (tagId: string): Promise<void> => {
    await deleteTagApi(tagId);
    setTags((prev) => prev.filter((tag) => tag.id !== tagId));
    setContacts((prev) =>
      prev.map((contact) => ({
        ...contact,
        tags: contact.tags.filter((tag) => tag.id !== tagId),
      }))
    );
  }, []);

  const assignContactTag = useCallback(async (contactId: string, tagId: string) => {
    const updated = await assignContactTagApi(contactId, tagId);
    setContacts((prev) => prev.map((contact) => (contact.id === contactId ? updated : contact)));
    return updated;
  }, []);

  const removeContactTag = useCallback(async (contactId: string, tagId: string) => {
    const updated = await removeContactTagApi(contactId, tagId);
    setContacts((prev) => prev.map((contact) => (contact.id === contactId ? updated : contact)));
    return updated;
  }, []);

  const syncContacts = useCallback(async (): Promise<ContactSyncSummary> => {
    const summary = await syncContactsApi();
    await refresh();
    return summary;
  }, [refresh]);

  const syncContact = useCallback(async (contactId: string): Promise<ContactSyncSummary> => {
    const summary = await syncContactApi(contactId);
    await refresh();
    return summary;
  }, [refresh]);

  return {
    tags,
    contacts,
    total,
    loading,
    error,
    reload: load,
    searchContacts: loadContacts,
    refresh,
    createTag,
    deleteTag,
    assignContactTag,
    removeContactTag,
    syncContacts,
    syncContact,
  };
}
