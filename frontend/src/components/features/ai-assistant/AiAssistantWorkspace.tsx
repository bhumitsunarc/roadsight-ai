"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  Bot,
  Cpu,
  Database,
  Loader2,
  RefreshCw,
  Send,
  Trash2,
  User,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  useAiStatusQuery,
  useChatMutation,
  useInspectionsQuery,
} from "@/lib/api/endpoints";
import type {
  AgentRole,
  ApiError,
  ChatCitation,
  ChatMessageTurn,
} from "@/lib/api/types";
import { cn, formatDateTime } from "@/lib/utils";

interface TranscriptMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  agentUsed?: string;
  model?: string;
  ragStatus?: "disabled" | "unconfigured" | "ready";
  ragContextUsed?: boolean;
  warnings?: string[];
  citations?: ChatCitation[];
}

const QUICK_PROMPTS: Array<{ label: string; role: AgentRole; prompt: string }> = [
  {
    label: "HMA Compaction & Wastage Rules",
    role: "measurement_estimation",
    prompt:
      "Explain why RoadSight AI applies deterministic compaction and wastage allowances separately to hot mix asphalt pothole repairs.",
  },
  {
    label: "Critical Pothole Field Triage",
    role: "road_inspection",
    prompt:
      "Provide a structured field inspection checklist for a critical wheel-path pothole deeper than 75 mm before repair dispatch.",
  },
  {
    label: "Corridor Repair Brief Template",
    role: "report_knowledge",
    prompt:
      "Draft an engineering inspection report summary structure separating physically verified measurements from visual estimates.",
  },
];

export function AiAssistantWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const aiStatusQuery = useAiStatusQuery();
  const inspectionsQuery = useInspectionsQuery({ page: 1, page_size: 20 });
  const chatMutation = useChatMutation();

  const [agentRole, setAgentRole] = React.useState<AgentRole>("auto");
  const [useRag, setUseRag] = React.useState<boolean>(false);
  const [inspectionId, setInspectionId] = React.useState<string>("none");
  const [input, setInput] = React.useState("");
  const [messages, setMessages] = React.useState<TranscriptMessage[]>([]);
  const [chatError, setChatError] = React.useState<ApiError | null>(null);

  const transcriptEndRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({
      behavior: shouldReduceMotion ? "auto" : "smooth",
    });
  }, [messages, chatMutation.isPending, shouldReduceMotion]);

  const geminiConfigured = aiStatusQuery.data?.gemini?.configured ?? false;

  const submitPrompt = async (promptText: string, overrideRole?: AgentRole) => {
    const trimmed = promptText.trim();
    if (!trimmed) return;

    setChatError(null);
    const activeRole = overrideRole ?? agentRole;
    if (overrideRole) setAgentRole(overrideRole);

    const history: ChatMessageTurn[] = messages.slice(-20).map((m) => ({
      role: m.role,
      content: m.content,
    }));

    const userMsg: TranscriptMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: trimmed,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");

    try {
      const res = await chatMutation.mutateAsync({
        message: trimmed,
        agent_role: activeRole,
        use_rag: useRag,
        inspection_id: inspectionId === "none" ? null : inspectionId,
        conversation_history: history,
      });

      const assistantMsg: TranscriptMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: res.reply,
        timestamp: res.timestamp,
        agentUsed: res.agent_used,
        model: res.model,
        ragStatus: res.rag_status,
        ragContextUsed: res.rag_context_used,
        warnings: res.warnings,
        citations: res.citations,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const apiErr = err as ApiError;
      setChatError(apiErr);
      toast.error(
        apiErr?.code === "AI_NOT_CONFIGURED"
          ? "Gemini API Key Not Configured"
          : "AI Assistant Error",
        { description: apiErr?.message }
      );
    }
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitPrompt(input);
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: "easeOut" as const },
      };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="AI Engineering Assistant"
        description="Multi-agent Gemini workspace prepared for road inspection triage, estimation guidance, and RAG specification retrieval."
        badge={
          <StatusBadge
            status={
              aiStatusQuery.isLoading
                ? "pending"
                : geminiConfigured
                ? "ready"
                : "unconfigured"
            }
            label={
              aiStatusQuery.isLoading
                ? "Checking Gemini..."
                : geminiConfigured
                ? `Gemini Ready (${aiStatusQuery.data?.gemini.model})`
                : "Gemini Unconfigured"
            }
          />
        }
        actions={
          <>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void aiStatusQuery.refetch()}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              <span>Check AI Status</span>
            </Button>
            {messages.length > 0 && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setMessages([]);
                  setChatError(null);
                }}
              >
                <Trash2 className="size-3.5" aria-hidden="true" />
                <span>Clear Chat</span>
              </Button>
            )}
          </>
        }
      />

      <div className="mx-auto max-w-4xl space-y-4">
        {/* AI Readiness & Unconfigured Banner */}
        {aiStatusQuery.isLoading ? (
          <LoadingState rows={2} />
        ) : aiStatusQuery.isError ? (
          <ErrorState
            title="Unable to reach AI Status endpoint"
            error={aiStatusQuery.error}
            onRetry={() => void aiStatusQuery.refetch()}
          />
        ) : (
          !geminiConfigured && (
            <Alert variant="warning">
              <AlertTriangle className="size-4" aria-hidden="true" />
              <AlertTitle>GEMINI_API_KEY Not Configured on Backend</AlertTitle>
              <AlertDescription className="space-y-1.5">
                <p>
                  The FastAPI backend honestly reports{" "}
                  <code className="font-mono font-semibold">
                    gemini.configured = false
                  </code>
                  . Submitting a prompt returns{" "}
                  <code className="font-mono font-semibold">
                    503 AI_NOT_CONFIGURED
                  </code>{" "}
                  without fabricating responses.
                </p>
                <p>
                  To enable live Gemini responses, set{" "}
                  <code className="font-mono">GEMINI_API_KEY</code> in{" "}
                  <code className="font-mono">backend/.env</code> and restart
                  Uvicorn.{" "}
                  <Link href="/settings" className="font-medium underline">
                    View AI diagnostics
                  </Link>
                  .
                </p>
              </AlertDescription>
            </Alert>
          )
        )}

        {/* Controls Header Card */}
        <Card>
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>Agent Orchestrator &amp; Context</CardTitle>
                <CardDescription>
                  Select a logical agent role or leave on <code className="font-mono text-[11px]">auto</code> routing. Deterministic material math always runs in Python, never the LLM.
                </CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge
                  status={
                    aiStatusQuery.data?.rag?.embeddings_configured
                      ? "ready"
                      : "unconfigured"
                  }
                  label={`RAG: ${aiStatusQuery.data?.rag?.status ?? "unconfigured"}`}
                />
              </div>
            </div>
          </CardHeader>

          <CardContent>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="space-y-1">
                <Label htmlFor="ai-agent-role">Agent Role</Label>
                <Select
                  value={agentRole}
                  onValueChange={(v) => setAgentRole(v as AgentRole)}
                >
                  <SelectTrigger id="ai-agent-role">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="auto">Auto Orchestrator</SelectItem>
                    <SelectItem value="road_inspection">
                      Road Inspection Agent
                    </SelectItem>
                    <SelectItem value="measurement_estimation">
                      Measurement &amp; Estimation Agent
                    </SelectItem>
                    <SelectItem value="report_knowledge">
                      Report &amp; Knowledge Agent
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1">
                <Label htmlFor="ai-inspection-ctx">
                  Inspection Context (Optional)
                </Label>
                <Select value={inspectionId} onValueChange={setInspectionId}>
                  <SelectTrigger id="ai-inspection-ctx">
                    <SelectValue placeholder="No inspection attached" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="none">No specific inspection</SelectItem>
                    {(inspectionsQuery.data?.items ?? []).map((insp) => (
                      <SelectItem key={insp.id} value={insp.id}>
                        {insp.title}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="flex items-end">
                <label className="flex h-9 w-full cursor-pointer items-center justify-between rounded-md border border-input bg-card px-3 text-xs font-medium text-foreground">
                  <span className="inline-flex items-center gap-1.5">
                    <Database className="size-3.5 text-primary" aria-hidden="true" />
                    <span>Use RAG Retrieval</span>
                  </span>
                  <input
                    type="checkbox"
                    checked={useRag}
                    onChange={(e) => setUseRag(e.target.checked)}
                    className="size-4 rounded border-input accent-primary"
                  />
                </label>
              </div>
            </div>

            {/* Quick Prompt Chips */}
            <div className="mt-3 flex flex-wrap gap-2">
              {QUICK_PROMPTS.map((chip) => (
                <Button
                  key={chip.label}
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void submitPrompt(chip.prompt, chip.role)}
                  disabled={chatMutation.isPending}
                >
                  <Cpu className="size-3.5" aria-hidden="true" />
                  <span>{chip.label}</span>
                </Button>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Chat Transcript */}
        <Card>
          <CardContent className="p-4 sm:p-5 space-y-4">
            <div
              className="min-h-[300px] max-h-[480px] overflow-y-auto space-y-3 pr-1"
              aria-live="polite"
            >
              {messages.length === 0 ? (
                <EmptyState
                  icon={Bot}
                  title="Start an Engineering Conversation"
                  description="Ask about inspection triage, repair specifications, or material estimation allowances. Quick prompt buttons above submit real requests to POST /api/v1/chat."
                />
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={cn(
                      "rounded-lg border p-3.5 text-sm",
                      msg.role === "user"
                        ? "ml-6 sm:ml-12 border-primary/30 bg-primary/5"
                        : "mr-6 sm:mr-12 border-border bg-card"
                    )}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-1.5 border-b border-border/50">
                      <span className="inline-flex items-center gap-1.5 font-heading text-xs font-semibold text-foreground">
                        {msg.role === "user" ? (
                          <User className="size-3.5 text-primary" aria-hidden="true" />
                        ) : (
                          <Bot className="size-3.5 text-primary" aria-hidden="true" />
                        )}
                        <span>{msg.role === "user" ? "Engineer" : msg.agentUsed || "RoadSight AI"}</span>
                      </span>

                      <div className="flex flex-wrap items-center gap-1.5">
                        {msg.model && (
                          <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                            {msg.model}
                          </code>
                        )}
                        {msg.ragStatus && (
                          <StatusBadge
                            status={
                              msg.ragStatus === "ready"
                                ? "ready"
                                : msg.ragStatus === "unconfigured"
                                ? "unconfigured"
                                : "disabled"
                            }
                            label={`RAG: ${msg.ragStatus}`}
                            showIcon={false}
                          />
                        )}
                        <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
                          {formatDateTime(msg.timestamp)}
                        </span>
                      </div>
                    </div>

                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-foreground">
                      {msg.content}
                    </p>

                    {msg.warnings && msg.warnings.length > 0 && (
                      <div className="mt-2.5 rounded border border-amber-300 bg-amber-50/70 px-2.5 py-1.5 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
                        {msg.warnings.map((w, idx) => (
                          <p key={idx}>{w}</p>
                        ))}
                      </div>
                    )}

                    {msg.citations && msg.citations.length > 0 && (
                      <div className="mt-2.5 space-y-1 border-t border-border/60 pt-2 text-xs">
                        <span className="font-heading text-[11px] font-semibold text-muted-foreground">
                          RAG Citations
                        </span>
                        {msg.citations.map((cit, idx) => (
                          <div
                            key={idx}
                            className="rounded bg-muted/50 px-2 py-1 font-mono text-[11px]"
                          >
                            {cit.title || cit.document_id} (chunk {cit.chunk_index ?? 0})
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}

              {chatMutation.isPending && (
                <div className="flex items-center gap-2 rounded-lg border border-border bg-muted/40 px-3.5 py-2.5 text-xs text-muted-foreground">
                  <Loader2
                    className={cn(
                      "size-4 text-primary",
                      !shouldReduceMotion && "animate-spin"
                    )}
                    aria-hidden="true"
                  />
                  <span>Generating response...</span>
                </div>
              )}

              <div ref={transcriptEndRef} />
            </div>

            {chatError && (
              <ErrorState
                title={
                  chatError.code === "AI_NOT_CONFIGURED"
                    ? "Gemini Not Configured (503)"
                    : "Chat Request Failed"
                }
                error={chatError}
                onRetry={() => {
                  const lastUser = [...messages]
                    .reverse()
                    .find((m) => m.role === "user");
                  if (lastUser) {
                    void submitPrompt(lastUser.content);
                  }
                }}
              />
            )}

            {/* Prompt Composer */}
            <form onSubmit={handleFormSubmit} className="space-y-2.5 border-t border-border pt-3">
              <Label htmlFor="ai-prompt-input" className="sr-only">
                Engineering prompt
              </Label>
              <Textarea
                id="ai-prompt-input"
                rows={3}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                    e.preventDefault();
                    void submitPrompt(input);
                  }
                }}
                placeholder="Ask RoadSight AI about inspection triage, pavement specifications, or repair estimation methodology... (Ctrl+Enter to send)"
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] text-muted-foreground">
                  Calls <code className="font-mono">POST /api/v1/chat</code> · Agent:{" "}
                  <code className="font-mono">{agentRole}</code>
                </span>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  disabled={!input.trim() || chatMutation.isPending}
                >
                  <Send className="size-3.5" aria-hidden="true" />
                  <span>Send Prompt</span>
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </motion.div>
  );
}
