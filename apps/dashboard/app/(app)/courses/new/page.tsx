import { NewCourseView } from "@/components/course/new-course-view";

export default async function NewCoursePage({
  searchParams,
}: {
  searchParams: Promise<{ demand?: string }>;
}) {
  const { demand } = await searchParams;
  return <NewCourseView demandId={demand ?? null} />;
}
