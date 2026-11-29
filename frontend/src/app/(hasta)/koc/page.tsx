import { CoachScreen } from "@/components/patient/coach-screen";

export default async function Page({ searchParams }: { searchParams: Promise<{ not?: string | string[] }> }) {
  const { not: day } = await searchParams;
  const noteDay = typeof day === "string" && /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : undefined;
  return <CoachScreen noteDay={noteDay} />;
}
