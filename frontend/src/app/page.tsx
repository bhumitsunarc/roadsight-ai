import type { Metadata } from "next";
import { DashboardWorkspace } from "@/components/features/dashboard/DashboardWorkspace";

export const metadata: Metadata = {
  title: "Operations Dashboard",
};

export default function HomePage() {
  return <DashboardWorkspace />;
}
