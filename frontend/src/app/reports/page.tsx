import type { Metadata } from "next";
import { ReportsWorkspace } from "@/components/features/reports/ReportsWorkspace";

export const metadata: Metadata = {
  title: "Reports",
};

export default function ReportsPage() {
  return <ReportsWorkspace />;
}
