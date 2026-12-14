"use client";

import { useCallback, useState } from "react";
import type { ReactNode } from "react";
import { Bang } from "@/components/ui/icons";
import { Button } from "@/components/ui/primitives";
import { cn } from "@/lib/cn";

export interface ConfirmOptions {
  title: string;
  message?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  /** Danger actions (remove, disable) render the red button and warning icon. */
  danger?: boolean;
}

interface Pending extends ConfirmOptions {
  resolve: (confirmed: boolean) => void;
}

/**
 * Promise-based confirm popup manager.
 *
 * Usage:
 *   const { confirm, dialog } = useConfirm();
 *   if (await confirm({ title: "Remove member?", danger: true })) { ... }
 *   return (<>{dialog} ...page...</>);
 *
 * Each call awaits a real answer, so flows stay linear; more popups can
 * adopt the same hook without extra wiring.
 */
export function useConfirm() {
  const [pending, setPending] = useState<Pending | null>(null);

  const confirm = useCallback((options: ConfirmOptions) => {
    return new Promise<boolean>((resolve) => setPending({ ...options, resolve }));
  }, []);

  const settle = useCallback((result: boolean) => {
    setPending((prev) => {
      prev?.resolve(result);
      return null;
    });
  }, []);

  const dialog = pending ? <ConfirmDialogView pending={pending} onSettle={settle} /> : null;

  return { confirm, dialog };
}

function ConfirmDialogView({ pending, onSettle }: { pending: Pending; onSettle: (result: boolean) => void }) {
  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-[rgba(9,30,66,.5)] p-5"
      onClick={(e) => {
        if (e.target === e.currentTarget) onSettle(false);
      }}
    >
      <div
        role="alertdialog"
        aria-modal="true"
        className="w-full max-w-[400px] animate-[pop_.15s_ease-out] rounded-xl bg-card p-5 shadow-modal"
      >
        <div className="flex items-start gap-2.5">
          <span className={cn("mt-0.5 grid h-6 w-6 flex-none place-items-center rounded-full", pending.danger ? "bg-danger-bg text-danger" : "bg-brand-bg text-brand-dark")}>
            <Bang size={12} />
          </span>
          <div>
            <h3 className="text-[15px] font-semibold tracking-[-0.01em]">{pending.title}</h3>
            {pending.message ? (
              <p className="mt-1.5 text-[12.5px] leading-relaxed text-mute">{pending.message}</p>
            ) : null}
          </div>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button onClick={() => onSettle(false)}>{pending.cancelLabel ?? "Cancel"}</Button>
          <Button variant={pending.danger ? "danger" : "grn"} onClick={() => onSettle(true)}>
            {pending.confirmLabel ?? "Confirm"}
          </Button>
        </div>
      </div>
    </div>
  );
}
