"use client";

import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import type { CourseFile } from "@/lib/types";
import { canManageTeam } from "@/lib/roles";
import { AdminPanel, EmptyState } from "@/components/course/course-ui";
import { Button, Lozenge, Pill } from "@/components/ui/primitives";
import { AddAssetModal } from "@/components/course/modals/add-asset-modal";

export function AssetsTab({ detail }: { detail: CourseDetailModel }) {
  const { user } = useAuth();
  const { courseActions } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const canManageCourses = canManageTeam(user?.role ?? "");
  const { course } = detail;

  const [showAddAsset, setShowAddAsset] = useState(false);

  if (!course) return null;

  const files = course.files ?? [];

  async function handleRemoveFile(file: CourseFile) {
    if (!course) return;
    const ok = await confirm({
      title: `Remove "${file.name}"?`,
      message: "The asset is removed from the course and will no longer be referenced. This can't be undone.",
      confirmLabel: "Remove asset",
      danger: true,
    });
    if (!ok) return;
    await courseActions.removeCourseFile(course.id, file.id);
  }

  return (
    <div className="space-y-4">
      <AdminPanel
        title={`Course assets (${files.length})`}
        sub="Reference PDFs and workbooks attached to this course."
        aside={
          <Button
            size="sm"
            variant="pri"
            disabled={!canManageCourses}
            onClick={() => setShowAddAsset(true)}
          >
            + Add asset
          </Button>
        }
      >
        {files.length === 0 ? (
          <EmptyState>No assets uploaded yet. Use “Add asset” to register the first file.</EmptyState>
        ) : (
          <div className="space-y-2">
            {files.map((file) => (
              <div
                key={file.id}
                className="flex items-center gap-2.5 rounded-lg border border-line bg-col/40 px-3 py-2 text-[12.5px]"
              >
                <Lozenge tone="neutral">{file.kind}</Lozenge>
                <div className="min-w-0 flex-1">
                  <div className="truncate font-medium text-ink">{file.name}</div>
                  {file.description ? (
                    <div className="text-[11.5px] text-ink-2">{file.description}</div>
                  ) : null}
                  <div className="text-[11px] text-mute">{file.size} · {file.chunks} AI chunks</div>
                </div>
                {file.status === "pending" ? <Pill tone="warn">pending</Pill> : null}
                {canManageCourses ? (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => void handleRemoveFile(file)}
                  >
                    Remove
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </AdminPanel>

      {showAddAsset ? <AddAssetModal detail={detail} onClose={() => setShowAddAsset(false)} /> : null}
      {dialog}
    </div>
  );
}
