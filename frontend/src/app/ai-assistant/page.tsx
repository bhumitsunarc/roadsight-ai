import type { Metadata } from "next";
import { AiAssistantWorkspace } from "@/components/features/ai-assistant/AiAssistantWorkspace";

export const metadata: Metadata = {
  title: "AI Assistant",
};

export default function AiAssistantPage() {
  return <AiAssistantWorkspace />;
}
