"use client";

import { useRef, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import type { AdminSettingsDoc } from "@/lib/types";
import { apiErrorMessage } from "@/lib/api-error";
import { Button, Toggle } from "@/components/ui/primitives";
import { Segmented, SettingRow, SettingsBody, SettingsCard, SettingsHead, Field, settingsInput } from "@/components/ui/settings";
import { KFlowLogo } from "@/components/ui/kflow-logo";
import { cn } from "@/lib/cn";

const MAX_LOGO_BYTES = 256 * 1024;

const THEME_OPTIONS = [
  { value: "system" as const, label: "System" },
  { value: "light" as const, label: "Light" },
  { value: "dark" as const, label: "Dark" },
];

/** Workspace logo. Hover reveals the upload affordance; admins only. */
function LogoBadge({
  logoUrl,
  canEdit,
  onFile,
  onRemove,
}: {
  logoUrl: string | null;
  canEdit: boolean;
  onFile: (file: File) => void;
  onRemove: () => void;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  return (
    <div className="group relative h-16 w-16 flex-none">
      <label
        className={cn(
          "block h-full w-full overflow-hidden rounded-xl border border-line bg-col",
          canEdit && "cursor-pointer"
        )}
      >
        {logoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- workspace-uploaded logo, not an optimization target
          <img src={logoUrl} alt="Workspace logo" className="h-full w-full object-contain" />
        ) : (
          <span className="grid h-full w-full place-items-center">
            <KFlowLogo size={34} className="text-ink-2" />
          </span>
        )}
        {canEdit ? (
          <span className="absolute inset-0 hidden items-center justify-center bg-black/55 text-[10px] font-bold tracking-wide text-white uppercase group-hover:flex">
            {logoUrl ? "Change" : "Upload"}
          </span>
        ) : null}
        <input
          ref={fileRef}
          type="file"
          accept=".svg,.png,.jpg,.jpeg,.webp,image/svg+xml,image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) onFile(file);
            if (fileRef.current) fileRef.current.value = "";
          }}
        />
      </label>
      {canEdit && logoUrl ? (
        <button
          type="button"
          aria-label="Remove logo"
          onClick={onRemove}
          className="absolute -top-1.5 -right-1.5 hidden h-5 w-5 place-items-center rounded-full border border-line bg-card text-[11px] leading-none text-mute shadow-sm hover:text-ink group-hover:grid"
        >
          ×
        </button>
      ) : null}
    </div>
  );
}

export function GeneralTab({
  doc,
  canEdit,
  onNameChange,
  onEmailChange,
  onTagsChange,
  onPhonePrivacyChange,
  onEmailPrivacyChange,
}: {
  doc: AdminSettingsDoc;
  canEdit: boolean;
  onNameChange: (value: string) => void;
  onEmailChange: (value: string) => void;
  onTagsChange: (value: string[]) => void;
  onPhonePrivacyChange: (value: boolean) => void;
  onEmailPrivacyChange: (value: boolean) => void;
}) {
  const { workspace, refresh } = useAuth();
  const { data, setSetting, toast } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const [logoVersion, setLogoVersion] = useState(0);
  const [logoBusy, setLogoBusy] = useState(false);
  const [newTag, setNewTag] = useState("");

  const logoUrl = workspace?.logoUrl
    ? `${workspace.logoUrl}${workspace.logoUrl.includes("?") ? "&" : "?"}v=${logoVersion}`
    : null;

  async function uploadLogo(file: File) {
    if (file.size > MAX_LOGO_BYTES) {
      toast("Logo must be 256 KB or smaller", undefined);
      return;
    }
    setLogoBusy(true);
    try {
      const response = await fetch("/api/admin/branding/logo", {
        method: "PUT",
        headers: { "content-type": file.type || "application/octet-stream" },
        body: await file.arrayBuffer(),
      });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Upload failed"), undefined);
        return;
      }
      await refresh();
      setLogoVersion((v) => v + 1);
      toast("Logo updated", "Shows in the sidebar right away");
    } catch {
      toast("Could not reach the KFlow API", undefined);
    } finally {
      setLogoBusy(false);
    }
  }

  async function removeLogo() {
    const ok = await confirm({
      title: "Remove the workspace logo?",
      message: "The sidebar and sign-in pages go back to the default KFlow mark.",
      confirmLabel: "Remove logo",
      danger: true,
    });
    if (!ok) return;
    setLogoBusy(true);
    try {
      const response = await fetch("/api/admin/branding/logo", { method: "DELETE" });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Could not remove the logo"), undefined);
        return;
      }
      await refresh();
      setLogoVersion((v) => v + 1);
      toast("Logo removed", "Back to the default KFlow mark");
    } catch {
      toast("Could not reach the KFlow API", undefined);
    } finally {
      setLogoBusy(false);
    }
  }

  function addTag() {
    const tag = newTag.trim();
    if (!tag) {
      toast("Give the tag a name", undefined);
      return;
    }
    if (doc.tags.some((t) => t.toLowerCase() === tag.toLowerCase())) {
      toast("That tag already exists", undefined);
      return;
    }
    onTagsChange([...doc.tags, tag]);
    setNewTag("");
  }

  async function removeTag(tag: string) {
    const ok = await confirm({
      title: `Remove tag "${tag}"?`,
      message: "It leaves the workspace vocabulary and its escalation rule is removed too when you save.",
      confirmLabel: "Remove tag",
      danger: true,
    });
    if (!ok) return;
    onTagsChange(doc.tags.filter((t) => t !== tag));
  }

  return (
    <>
      <SettingsCard>
        <SettingsHead title="Workspace details" desc="Basics your teammates and customers will see." />
        <div className="flex items-center gap-4 px-5 py-4">
          <LogoBadge logoUrl={logoUrl} canEdit={canEdit} onFile={(f) => void uploadLogo(f)} onRemove={() => void removeLogo()} />
          <div className="min-w-0">
            <div className="truncate text-[13px] font-semibold text-ink">{doc.workspaceName}</div>
            <p className="mt-0.5 text-[11.5px] leading-snug text-mute">
              {logoBusy ? "Working…" : "Hover the logo to change it — shown in the sidebar. SVG or PNG, up to 256 KB."}
            </p>
          </div>
        </div>
        <div className="grid gap-4 border-t border-line px-5 py-5 sm:grid-cols-2">
          <Field label="Workspace name" hint="Shown in emails and WhatsApp templates">
            <input
              className={settingsInput}
              value={doc.workspaceName}
              disabled={!canEdit}
              onChange={(e) => onNameChange(e.target.value)}
            />
          </Field>
          <Field label="Support email" hint="Replies go here when a teammate is unavailable">
            <input
              className={settingsInput}
              value={doc.supportEmail ?? ""}
              placeholder="you@yourdomain.com"
              disabled={!canEdit}
              onChange={(e) => onEmailChange(e.target.value)}
            />
          </Field>
        </div>
      </SettingsCard>

      <SettingsCard>
        <SettingsHead title="Contact privacy" desc="Control what appears in lists and details across the dashboard." />
        <SettingsBody>
          <SettingRow title="Mask phone numbers" desc="Show the start and last four digits. Hover or focus to reveal the full number.">
            <Toggle on={doc.maskPhoneNumbers} disabled={!canEdit} aria-label="Mask phone numbers" onClick={() => onPhonePrivacyChange(!doc.maskPhoneNumbers)} />
          </SettingRow>
          <SettingRow title="Mask email addresses" desc="Show a few letters and the domain. Hover or focus to reveal the full address.">
            <Toggle on={doc.maskEmailAddresses} disabled={!canEdit} aria-label="Mask email addresses" onClick={() => onEmailPrivacyChange(!doc.maskEmailAddresses)} />
          </SettingRow>
        </SettingsBody>
      </SettingsCard>

      <SettingsCard>
        <SettingsHead
          title="Tags"
          desc="The workspace vocabulary. The AI labels chats and sessions with these; escalation only assigns pickup times per tag."
          aside={
            canEdit ? (
              <div className="flex items-center gap-2">
                <input
                  className={`${settingsInput} w-40`}
                  value={newTag}
                  placeholder="New tag"
                  onChange={(e) => setNewTag(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") addTag();
                  }}
                />
                <Button size="sm" variant="pri" onClick={addTag}>
                  Add
                </Button>
              </div>
            ) : null
          }
        />
        <div className="px-5 py-4">
          {doc.tags.length ? (
            <div className="flex flex-wrap gap-1.5">
              {doc.tags.map((tag) => (
                <span
                  key={tag}
                  className="flex h-7 items-center gap-1.5 rounded-full border border-line-2 bg-card px-2.5 text-[12px] font-medium text-ink-2"
                >
                  {tag}
                  {canEdit ? (
                    <button
                      type="button"
                      aria-label={`Remove tag ${tag}`}
                      onClick={() => void removeTag(tag)}
                      className="text-mute transition-colors hover:text-danger"
                    >
                      ×
                    </button>
                  ) : null}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-[12.5px] text-mute">No tags yet — add the first one so chats can be classified.</p>
          )}
          <p className="mt-3 text-[11.5px] text-mute">
            Removing a tag also removes its escalation rule. Rules live under Escalation.
          </p>
        </div>
      </SettingsCard>

      <SettingsCard>
        <SettingsHead title="Preferences" desc="Appearance is saved per browser." />
        <SettingsBody>
          <SettingRow title="Appearance" desc="Follow your OS, or pin KFlow to light or dark.">
            <Segmented
              value={data.settings.theme}
              options={THEME_OPTIONS}
              onChange={(theme) => {
                setSetting("theme", theme);
                toast(
                  theme === "system" ? "Theme set to System" : theme === "dark" ? "Dark theme on" : "Light theme on",
                  theme === "system" ? "Follows your OS appearance" : undefined
                );
              }}
            />
          </SettingRow>
        </SettingsBody>
      </SettingsCard>
      {dialog}
    </>
  );
}
