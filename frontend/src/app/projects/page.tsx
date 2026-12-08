import type { Metadata } from "next";
import { ProjectsWorkspace } from "@/components/features/projects/ProjectsWorkspace";

export const metadata: Metadata = {
  title: "Projects & Roads",
};

export default function ProjectsPage() {
  return <ProjectsWorkspace />;
}
