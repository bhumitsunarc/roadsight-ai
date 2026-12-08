import type { Metadata } from "next";
import { RoadMapWorkspace } from "@/components/features/road-map/RoadMapWorkspace";

export const metadata: Metadata = {
  title: "Road Map",
};

export default function RoadMapPage() {
  return <RoadMapWorkspace />;
}
