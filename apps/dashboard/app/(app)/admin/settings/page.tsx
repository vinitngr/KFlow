import { Suspense } from "react";
import { SettingsView } from "@/components/views/settings/settings-view";

/** Suspense boundary required: the settings tabs read `?tab=` from the URL
 * via useSearchParams, which is client-only during prerender. */
export default function AdminSettingsPage() {
  return (
    <Suspense
      fallback={
        <div className="grid min-h-[60vh] place-items-center text-[13px] text-mute">Loading settings…</div>
      }
    >
      <SettingsView />
    </Suspense>
  );
}
