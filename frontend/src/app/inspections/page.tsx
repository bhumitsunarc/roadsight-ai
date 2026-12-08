import type { Metadata } from "next";
import { InspectionsWorkspace } from "@/components/features/inspections/InspectionsWorkspace";

export const metadata: Metadata = {
  title: "Inspections",
};

export default function InspectionsPage() {
  return <InspectionsWorkspace />;
}
