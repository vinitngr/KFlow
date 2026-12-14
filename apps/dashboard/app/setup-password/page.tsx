import { PasswordTokenForm } from "@/components/auth/password-token-form";

export const metadata = { title: "Set your password · KFlow" };

interface SetupPasswordPageProps {
  searchParams: Promise<{ token?: string | string[] }>;
}

export default async function SetupPasswordPage({ searchParams }: SetupPasswordPageProps) {
  const { token } = await searchParams;
  const value = Array.isArray(token) ? (token[0] ?? "") : (token ?? "");
  return <PasswordTokenForm mode="setup" token={value} />;
}
