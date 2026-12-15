"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { Button } from "@/components/ui/primitives";
import { Modal, modalInputCls, modalLabelCls } from "@/components/ui/modal";

/** Add a person to an audience pool from a popup, not an inline row. */
export function AddPersonModal({ defaultPool, onClose }: { defaultPool: string; onClose: () => void }) {
  const { data, addPerson } = useKFlow();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [poolId, setPoolId] = useState(defaultPool);

  const pool = poolId || data.groups[0]?.id || "";

  const submit = () => {
    if (!name.trim() || !phone.trim() || !pool) return;
    addPerson(pool, name.trim(), phone.trim());
    onClose();
  };

  return (
    <Modal
      label="Broadcast"
      title="Add a person to a pool"
      sub="They will appear in the pool and every future broadcast to it reaches them."
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="pri" disabled={!name.trim() || !phone.trim() || !pool} onClick={submit}>
            Add person
          </Button>
        </>
      }
    >
      <div className="grid gap-3.5 px-[22px] pb-6">
        <div className="grid gap-[5px]">
          <label className={modalLabelCls} htmlFor="ap-name">Name</label>
          <input
            id="ap-name"
            autoFocus
            className={modalInputCls}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Full name"
          />
        </div>
        <div className="grid gap-[5px]">
          <label className={modalLabelCls} htmlFor="ap-phone">Phone</label>
          <input
            id="ap-phone"
            className={modalInputCls}
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+91 …"
          />
        </div>
        <div className="grid gap-[5px]">
          <label className={modalLabelCls} htmlFor="ap-pool">Pool</label>
          <select
            id="ap-pool"
            className={modalInputCls}
            value={pool}
            onChange={(e) => setPoolId(e.target.value)}
          >
            {data.groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </div>
      </div>
    </Modal>
  );
}
