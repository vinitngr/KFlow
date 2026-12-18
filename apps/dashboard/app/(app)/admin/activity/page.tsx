import { Suspense } from "react";
import { ActivityView } from "@/components/views/activity-view";

export default function AdminActivityPage() {
  return (
    <Suspense fallback={<p className="px-8 pt-5 text-sm text-mute">Loading activity…</p>}>
      <ActivityView />
    </Suspense>
  );
}
