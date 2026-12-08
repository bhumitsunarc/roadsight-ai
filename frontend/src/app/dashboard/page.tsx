import type { Metadata } from "next";
import { DashboardWorkspace } from "@/components/features/dashboard/DashboardWorkspace";

export const metadata: Metadata = {
  title: "Dashboard",
};

export default function DashboardPage() {
  return <DashboardWorkspace />;
}
