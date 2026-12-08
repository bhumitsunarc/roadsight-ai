import type { Metadata } from "next";
import { PotholesWorkspace } from "@/components/features/potholes/PotholesWorkspace";

export const metadata: Metadata = {
  title: "Potholes",
};

export default function PotholesPage() {
  return <PotholesWorkspace />;
}
