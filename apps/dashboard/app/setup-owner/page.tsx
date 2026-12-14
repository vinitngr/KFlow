import { ClaimOwnerForm } from "@/components/auth/claim-owner-form";

export const metadata = { title: "Set up your workspace · KFlow" };

interface SetupOwnerPageProps {
  searchParams: Promise<{ token?: string | string[] }>;
}

export default async function SetupOwnerPage({ searchParams }: SetupOwnerPageProps) {
  const { token } = await searchParams;
  const value = Array.isArray(token) ? (token[0] ?? "") : (token ?? "");
  return <ClaimOwnerForm token={value} />;
}
