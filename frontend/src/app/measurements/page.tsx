import type { Metadata } from "next";
import { MeasurementsWorkspace } from "@/components/features/measurements/MeasurementsWorkspace";

export const metadata: Metadata = {
  title: "Measurements",
};

export default function MeasurementsPage() {
  return <MeasurementsWorkspace />;
}
