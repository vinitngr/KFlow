"use client";

import { useKFlow } from "@/hooks/use-kflow";
import { cn } from "@/lib/cn";
import { ChatModal } from "./chat-modal";
import { RefundModal } from "./refund-modal";
import { DemandModal } from "./demand-modal";
import { CourseModal } from "./course-modal";
import { MemberModal } from "./member-modal";

export function ModalHost() {
  const { modal, closeModal } = useKFlow();
  if (!modal) return null;

  const isChat = modal.k === "chat";
  const wide = isChat || modal.k === "course";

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
          "w-full animate-[pop_.15s_ease-out] rounded-xl bg-card shadow-modal",
          isChat
            ? "flex h-[92vh] max-w-[1120px] flex-col overflow-hidden"
            : cn("max-h-[92vh] overflow-auto", wide ? "max-w-[740px]" : "max-w-[600px]")
        )}
      >
        {modal.k === "chat" ? <ChatModal id={modal.id} /> : null}
        {modal.k === "refund" ? <RefundModal id={modal.id} /> : null}
        {modal.k === "demand" ? <DemandModal id={modal.id} /> : null}
        {modal.k === "course" ? <CourseModal id={modal.id} /> : null}
        {modal.k === "member" ? <MemberModal id={modal.id} /> : null}
      </div>
    </div>
  );
}
