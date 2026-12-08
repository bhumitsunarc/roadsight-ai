import type { Metadata } from "next";
import { EstimatesWorkspace } from "@/components/features/estimates/EstimatesWorkspace";

export const metadata: Metadata = {
  title: "Material Estimation",
};

export default function EstimatesPage() {
  return <EstimatesWorkspace />;
}
