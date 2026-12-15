"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { GroupKind } from "@/lib/types";
import { Button, Chip } from "@/components/ui/primitives";
import { Modal, modalInputCls, modalLabelCls } from "@/components/ui/modal";
import { GROUP_KINDS, KIND_LABEL } from "./broadcast-data";

/** Create an audience pool from a popup instead of the old inline panel. */
export function NewGroupModal({ onClose }: { onClose: () => void }) {
  const { createGroup } = useKFlow();
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [kind, setKind] = useState<GroupKind>("manual");

  const submit = () => {
    if (!name.trim()) return;
    createGroup(name.trim(), desc.trim(), kind);
    onClose();
  };

  return (
    <Modal
      label="Broadcast"
      title="New audience pool"
      sub="A pool is a group of people kept together for broadcasts. Automatic pools are maintained by KFlow; manual ones you curate."
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="pri" disabled={!name.trim()} onClick={submit}>
            Create pool
          </Button>
        </>
      }
    >
      <div className="grid gap-3.5 px-[22px] pb-6">
        <div className="grid gap-[5px]">
          <label className={modalLabelCls} htmlFor="ng-name">Pool name</label>
          <input
            id="ng-name"
            autoFocus
            className={modalInputCls}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. January cohort leads"
            onKeyDown={(e) => {
              if (e.key === "Enter") submit();
            }}
          />
        </div>
        <div className="grid gap-[5px]">
          <label className={modalLabelCls} htmlFor="ng-desc">What is it for?</label>
          <input
            id="ng-desc"
            className={modalInputCls}
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
            placeholder="Who ends up here and why"
          />
        </div>
        <div className="grid gap-[5px]">
          <span className={modalLabelCls}>Kind</span>
          <div className="flex flex-wrap gap-1.5">
            {GROUP_KINDS.map((k) => (
              <Chip key={k} active={kind === k} onClick={() => setKind(k)}>
                {KIND_LABEL[k]}
              </Chip>
            ))}
          </div>
        </div>
      </div>
    </Modal>
  );
}
