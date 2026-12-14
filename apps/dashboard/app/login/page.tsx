import { LoginView } from "@/components/views/login-view";

export const metadata = { title: "Sign in · KFlow" };

interface LoginPageProps {
  searchParams: Promise<{ next?: string | string[] }>;
}

export default async function LoginPage({ searchParams }: LoginPageProps) {
  const { next } = await searchParams;
  const target = Array.isArray(next) ? (next[0] ?? "/") : (next ?? "/");
  // Only allow relative, non-protocol-relative paths as redirect targets.
  const safeNext = target.startsWith("/") && !target.startsWith("//") ? target : "/";
  return <LoginView next={safeNext} />;
}
