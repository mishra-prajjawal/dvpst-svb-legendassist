import { Shared } from "./shared";
export default async function PublicPlan({ params }: { params: Promise<{ shareId: string }> }) {
  const { shareId } = await params;
  return <Shared id={shareId} />;
}
