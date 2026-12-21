"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { useTags } from "@/hooks/use-tags";
import { canManageTeam } from "@/lib/roles";
import type { Contact, Tag } from "@/lib/types";
import { AdminPanel, EmptyState, panelInputClass, panelSelectSmClass } from "@/components/course/course-ui";
import { Button, Chip, Lozenge, SearchInput } from "@/components/ui/primitives";

const TAG_TYPE_LABELS: Record<string, string> = {
  manual: "Manual",
  enrollment: "Enrollment",
  payment: "Payment",
  kipps: "Kipps",
  refund: "Refund",
  wishlist: "Wishlist",
  waitlist: "Waitlist",
  campaign: "Campaign",
  system: "System",
};

const fmtDate = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
    : "—";

function errorText(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export function TagsView() {
  const { user } = useAuth();
  const { toast } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const {
    tags,
    contacts,
    total,
    loading,
    error,
    searchContacts,
    createTag,
    deleteTag,
    assignContactTag,
    removeContactTag,
    syncContacts,
    syncContact,
  } = useTags();

  const canEdit = canManageTeam(user?.role ?? "");
  const [tab, setTab] = useState<"tags" | "contacts">("tags");
  const [newTagName, setNewTagName] = useState("");
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const assignableTags = tags.filter((tag) => tag.type === "manual");

  async function handleCreateTag(event: React.FormEvent) {
    event.preventDefault();
    const name = newTagName.trim();
    if (!name) return;
    setBusy("create-tag");
    try {
      const tag = await createTag(name);
      setNewTagName("");
      toast(`Tag "${tag.name}" created`, tag.kippsTagId ? "Mirrored to Kipps" : "Saved locally");
    } catch (err) {
      toast("Could not create the tag", errorText(err, "Try again."));
    } finally {
      setBusy(null);
    }
  }

  async function handleDeleteTag(tag: Tag) {
    const ok = await confirm({
      title: `Delete "${tag.name}"?`,
      message:
        "It is removed from every contact in KFlow and Kipps. Enrollments and other source records are not changed.",
      confirmLabel: "Delete tag",
      danger: true,
    });
    if (!ok) return;
    setBusy(`delete-tag-${tag.id}`);
    try {
      await deleteTag(tag.id);
      toast(`Tag "${tag.name}" deleted`, "Removed locally and from Kipps.");
    } catch (err) {
      toast("Could not delete the tag", errorText(err, "Try again."));
    } finally {
      setBusy(null);
    }
  }

  async function handleSearch(event: React.FormEvent) {
    event.preventDefault();
    setBusy("search");
    try {
      await searchContacts(search);
    } catch (err) {
      toast("Could not search contacts", errorText(err, "Try again."));
    } finally {
      setBusy(null);
    }
  }

  async function handleAssign(contact: Contact, tagId: string) {
    if (!tagId) return;
    setBusy(`assign-${contact.id}`);
    try {
      await assignContactTag(contact.id, tagId);
      toast(`Tag added to ${contact.name}`, "Mirrored to Kipps when configured");
    } catch (err) {
      toast("Could not add the tag", errorText(err, "Try again."));
    } finally {
      setBusy(null);
    }
  }

  async function handleRemove(contact: Contact, tag: Tag) {
    const ok = await confirm({
      title: `Remove "${tag.name}" from ${contact.name}?`,
      message: "The tag is removed in KFlow and mirrored to Kipps when configured. The contact itself is kept.",
      confirmLabel: "Remove tag",
      danger: true,
    });
    if (!ok) return;
    setBusy(`remove-${contact.id}-${tag.id}`);
    try {
      await removeContactTag(contact.id, tag.id);
      toast(`Tag removed from ${contact.name}`, "Mirrored to Kipps when configured");
    } catch (err) {
      toast("Could not remove the tag", errorText(err, "Try again."));
    } finally {
      setBusy(null);
    }
  }

  async function handleSync() {
    setBusy("sync");
    try {
      const summary = await syncContacts();
      if (summary.skipped) {
        toast(
          "Kipps sync is off",
          "Set KIPPS_API_TOKEN on the API server to enable contact mirroring."
        );
        return;
      }
      const pulled = summary.pulled.created + summary.pulled.updated;
      toast(
        "Tags and contacts synced with Kipps",
        `Pulled ${pulled} contacts (${summary.pulled.created} new, ${summary.pulled.updated} updated) · ${summary.pulled.tagsImported} new tags · pushed ${summary.pushed}${summary.failed ? ` · ${summary.failed} failed` : ""}`
      );
    } catch (err) {
      toast("Kipps sync failed", errorText(err, "Local data is unchanged; try again later."));
    } finally {
      setBusy(null);
    }
  }

  async function handleSyncContact(contact: Contact) {
    setBusy(`sync-contact-${contact.id}`);
    try {
      const summary = await syncContact(contact.id);
      if (summary.skipped) {
        toast(
          "Kipps sync is off",
          "Set KIPPS_API_TOKEN on the API server to enable contact mirroring."
        );
        return;
      }
      toast(
        `${contact.name} synced with Kipps`,
        `${summary.pulled.tagsImported} new tags imported · tags pushed${summary.failed ? ` · ${summary.failed} failed` : ""}`
      );
    } catch (err) {
      toast("Could not sync contact with Kipps", errorText(err, "Try again."));
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Admin / Tags &amp; contacts</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Tags &amp; contacts</h1>
        <div className="text-[13px] text-mute">
          Group contacts with tags. KFlow is the source of truth; changes mirror to Kipps when configured.
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        {error ? (
          <div className="mb-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[13px] text-danger">
            {error}
          </div>
        ) : null}

        {loading ? (
          <div className="rounded-lg border border-line bg-card px-3.5 py-6 text-center text-[13px] text-mute">
            Loading tags and contacts…
          </div>
        ) : (
          <div>
            <div className="mb-3.5 flex flex-wrap gap-1.5">
              <Chip active={tab === "tags"} onClick={() => setTab("tags")}>
                Tags
              </Chip>
              <Chip active={tab === "contacts"} onClick={() => setTab("contacts")}>
                Contacts · {total}
              </Chip>
            </div>
            <div className="grid gap-[18px]">
            {tab === "tags" ? (
            <AdminPanel
              title="Tag catalog"
              sub="Manual tags can be assigned to contacts. Enrollment and unpaid/payment tags follow each learner's records."
              aside={
                <>
                  {canEdit ? (
                    <form onSubmit={handleCreateTag} className="flex items-center gap-2">
                      <input
                        className={`${panelInputClass} w-64`}
                        value={newTagName}
                        placeholder="New tag name"
                        onChange={(event) => setNewTagName(event.target.value)}
                      />
                      <Button size="sm" variant="pri" disabled={busy !== null || !newTagName.trim()}>
                        Add tag
                      </Button>
                    </form>
                  ) : null}
                  {canEdit ? (
                    <Button size="sm" disabled={busy !== null} onClick={() => void handleSync()}>
                      {busy === "sync" ? "Syncing…" : "Sync tags & contacts"}
                    </Button>
                  ) : null}
                </>
              }
            >
              {tags.length === 0 ? (
                <EmptyState>No tags yet. Add a manual tag above; enrollment tags appear automatically.</EmptyState>
              ) : (
                <div className="max-h-[calc(100vh-320px)] overflow-auto rounded-lg border border-line">
                  <table className="w-full border-collapse">
                    <thead className="sticky top-0 z-10">
                      <tr>
                        {["Tag", "Slug", "Type", "Kipps", ...(canEdit ? [""] : [])].map((heading, index) => (
                          <th
                            key={index}
                            className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase"
                          >
                            {heading}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {tags.map((tag) => {
                        const deletable = canEdit && (tag.type === "manual" || tag.type === "kipps");
                        return (
                          <tr key={tag.id} className="border-t border-line">
                            <td className="px-3 py-2 text-[13px] font-medium">{tag.name}</td>
                            <td className="px-3 py-2 font-mono text-xs text-mute">{tag.slug}</td>
                            <td className="px-3 py-2">
                              <Lozenge tone={tag.type === "manual" ? "brand" : tag.type === "kipps" ? "accent" : "neutral"}>
                                {TAG_TYPE_LABELS[tag.type] ?? tag.type}
                              </Lozenge>
                            </td>
                            <td className="px-3 py-2">
                              <Lozenge tone={tag.kippsTagId ? "success" : "neutral"}>
                                {tag.kippsTagId ? "Synced" : "Local"}
                              </Lozenge>
                            </td>
                            {canEdit ? (
                              <td className="px-3 py-2 text-right">
                                {deletable ? (
                                  <Button
                                    size="sm"
                                    variant="ghost"
                                    disabled={busy !== null}
                                    onClick={() => void handleDeleteTag(tag)}
                                  >
                                    Delete
                                  </Button>
                                ) : null}
                              </td>
                            ) : null}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </AdminPanel>
            ) : null}

            {tab === "contacts" ? (
            <AdminPanel
              title={`Contacts · ${total}`}
              sub="Assign manual tags here; enrollment and unpaid tags update from their source records."
              aside={
                <form onSubmit={handleSearch} className="flex items-center gap-2">
                  <SearchInput
                    value={search}
                    placeholder="Name, phone or email"
                    onChange={(event) => setSearch(event.target.value)}
                  />
                  <Button size="sm" disabled={busy !== null}>
                    Search
                  </Button>
                </form>
              }
            >
              {contacts.length === 0 ? (
                <EmptyState>
                  {search.trim() ? "No contacts match that search." : "No contacts yet."}
                </EmptyState>
              ) : (
                <div className="max-h-[calc(100vh-320px)] overflow-auto rounded-lg border border-line">
                  <table className="w-full table-fixed border-collapse">
                    <thead className="sticky top-0 z-10">
                      <tr>
                        {["Contact", "Tags", "Kipps"].map((heading) => (
                          <th
                            key={heading}
                            className={`bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase ${
                              heading === "Contact" ? "w-[30%]" : heading === "Tags" ? "w-[52%]" : "w-[18%]"
                            }`}
                          >
                            {heading}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {contacts.map((contact) => {
                        const assignedIds = new Set(contact.tags.map((tag) => tag.id));
                        const available = assignableTags.filter((tag) => !assignedIds.has(tag.id));
                        return (
                          <tr key={contact.id} className="border-t border-line align-top">
                            <td className="px-3 py-2.5 text-[13px]">
                              <b className="block truncate font-semibold">{contact.name}</b>
                              <span className="text-xs text-mute"><ContactDetail value={contact.phone} kind="phone" /></span>
                              {contact.email ? (
                                <span className="block truncate text-xs text-mute"><ContactDetail value={contact.email} kind="email" /></span>
                              ) : null}
                              <span className="text-[11px] text-mute capitalize">Source: {contact.source}</span>
                            </td>
                            <td className="px-3 py-2.5">
                              <div className="flex max-h-24 flex-wrap items-center gap-1 overflow-y-auto pr-1">
                                {contact.tags.length === 0 ? (
                                  <span className="text-xs text-mute">No tags</span>
                                ) : null}
                                {contact.tags.map((tag) => (
                                  <span
                                    key={tag.id}
                                    title={tag.name}
                                    className="inline-flex max-w-[160px] items-center gap-1 rounded-full border border-line-2 bg-card px-1.5 py-0.5 text-[10.5px] font-medium text-ink-2"
                                  >
                                    <span className="truncate">{tag.name}</span>
                                    {canEdit && tag.type === "manual" ? (
                                      <button
                                        type="button"
                                        aria-label={`Remove ${tag.name} from ${contact.name}`}
                                        className="flex-none text-mute hover:text-danger"
                                        disabled={busy !== null}
                                        onClick={() => void handleRemove(contact, tag)}
                                      >
                                        ×
                                      </button>
                                    ) : null}
                                  </span>
                                ))}
                              </div>
                              {canEdit && available.length > 0 ? (
                                <select
                                  aria-label={`Add a tag to ${contact.name}`}
                                  className={`${panelSelectSmClass} mt-2`}
                                  value=""
                                  disabled={busy !== null}
                                  onChange={(event) => {
                                    void handleAssign(contact, event.target.value);
                                    event.target.value = "";
                                  }}
                                >
                                  <option value="">+ Add tag…</option>
                                  {available.map((tag) => (
                                    <option key={tag.id} value={tag.id}>
                                      {tag.name}
                                    </option>
                                  ))}
                                </select>
                              ) : null}
                            </td>
                          <td className="px-3 py-2.5">
                            <Lozenge tone={contact.kippsContactId ? "success" : "neutral"}>
                              {contact.kippsContactId ? "Synced" : "Not synced"}
                            </Lozenge>
                            {contact.kippsSyncedAt ? (
                              <div className="mt-1 text-[11px] text-mute" title={contact.kippsSyncedAt}>
                                {fmtDate(contact.kippsSyncedAt)}
                              </div>
                            ) : null}
                            {canEdit ? (
                              <Button
                                size="sm"
                                variant="ghost"
                                disabled={busy !== null}
                                onClick={() => void handleSyncContact(contact)}
                              >
                                {busy === `sync-contact-${contact.id}` ? "Syncing…" : "Sync"}
                              </Button>
                            ) : null}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                </div>
              )}
            </AdminPanel>
            ) : null}
            </div>
          </div>
        )}
      </div>
      {dialog}
    </>
  );
}
