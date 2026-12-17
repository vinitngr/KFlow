"use client";

import { useKFlow } from "@/hooks/use-kflow";
import { cn } from "@/lib/cn";
import { RefundModal } from "./refund-modal";
import { DemandModal } from "./demand-modal";

export function ModalHost() {
  const { modal, closeModal } = useKFlow();
  if (!modal) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(9,30,66,.5)] p-5"
      onClick={(e) => {
        if (e.target === e.currentTarget) closeModal();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        className={cn(
          "w-full max-h-[92vh] max-w-[600px] overflow-auto animate-[pop_.15s_ease-out] rounded-xl bg-card shadow-modal",
        )}
      >
        {modal.k === "refund" ? <RefundModal id={modal.id} /> : null}
        {modal.k === "demand" ? <DemandModal id={modal.id} /> : null}
      </div>
    </div>
  );
}
