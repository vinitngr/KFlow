import { SessionGate } from "@/components/auth/session-gate";
import { AppShell } from "@/components/shell/app-shell";
import { RefundProvider } from "@/hooks/use-refunds";
import { ModalHost } from "@/components/modals/modal-host";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionGate>
      <RefundProvider><AppShell>{children}</AppShell><ModalHost /></RefundProvider>
    </SessionGate>
  );
}
