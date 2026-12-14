import type { Metadata } from "next";
import "./globals.css";
import { KFlowProvider } from "@/hooks/use-kflow";
import { AuthProvider } from "@/hooks/use-auth";
import { ModalHost } from "@/components/modals/modal-host";

export const metadata: Metadata = {
  title: "KFlow · Ops layer for Kipps.ai",
  description: "Conversations, refunds, demand and routing for the Kipps.ai team.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full" suppressHydrationWarning>
      <head>
        <script
          // Apply the saved theme before first paint so dark mode never flashes light.
          dangerouslySetInnerHTML={{
            __html: `(function(){try{var t=localStorage.getItem("kflow.theme")||"system";var d=t==="dark"||(t==="system"&&window.matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.classList.toggle("dark",d);}catch(e){}})();`,
          }}
        />
      </head>
      <body className="flex h-full" suppressHydrationWarning>
        <KFlowProvider>
          <AuthProvider>
            {children}
            <ModalHost />
          </AuthProvider>
        </KFlowProvider>
      </body>
    </html>
  );
}
