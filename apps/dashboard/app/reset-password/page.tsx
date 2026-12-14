import { PasswordTokenForm } from "@/components/auth/password-token-form";

export const metadata = { title: "Reset password · KFlow" };

interface ResetPasswordPageProps {
  searchParams: Promise<{ token?: string | string[] }>;
}

export default async function ResetPasswordPage({ searchParams }: ResetPasswordPageProps) {
  const { token } = await searchParams;
  const value = Array.isArray(token) ? (token[0] ?? "") : (token ?? "");
  return <PasswordTokenForm mode="reset" token={value} />;
}
