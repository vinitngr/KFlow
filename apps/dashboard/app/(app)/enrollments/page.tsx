import { EnrollmentsView } from "@/components/views/enrollments-view";

export default async function EnrollmentsPage({
  searchParams,
}: {
  searchParams: Promise<{ enrollment?: string; order?: string }>;
}) {
  const { enrollment, order } = await searchParams;
  return <EnrollmentsView focusEnrollmentId={enrollment} focusOrderId={order} />;
}
