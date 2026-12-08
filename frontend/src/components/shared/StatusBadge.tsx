import * as React from "react";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  PauseCircle,
  SlidersHorizontal,
  UploadCloud,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";

export type SemanticStatus =
  | "critical"
  | "failed"
  | "high"
  | "uncalibrated"
  | "medium"
  | "estimated"
  | "demo"
  | "low"
  | "completed"
  | "physically_verified"
  | "healthy"
  | "active"
  | "repaired"
  | "finalized"
  | "processing"
  | "uploaded"
  | "ready"
  | "operational"
  | "configured"
  | "calibrated"
  | "scheduled"
  | "in_progress"
  | "open"
  | "pending"
  | "draft"
  | "not_integrated"
  | "unconfigured"
  | "unreachable"
  | "disabled";

interface StatusMeta {
  label: string;
  classes: string;
  Icon: LucideIcon;
}

const STATUS_MAP: Record<string, StatusMeta> = {
  critical: {
    label: "Critical",
    classes:
      "bg-[#FEE2E2] text-[#991B1B] border-[#FCA5A5] dark:bg-[#450A0A] dark:text-[#FECACA] dark:border-[#991B1B]",
    Icon: AlertOctagon,
  },
  failed: {
    label: "Failed",
    classes:
      "bg-[#FEE2E2] text-[#991B1B] border-[#FCA5A5] dark:bg-[#450A0A] dark:text-[#FECACA] dark:border-[#991B1B]",
    Icon: AlertOctagon,
  },
  unreachable: {
    label: "Unreachable",
    classes:
      "bg-[#FEE2E2] text-[#991B1B] border-[#FCA5A5] dark:bg-[#450A0A] dark:text-[#FECACA] dark:border-[#991B1B]",
    Icon: AlertOctagon,
  },
  high: {
    label: "High",
    classes:
      "bg-[#FFEDD5] text-[#9A3412] border-[#FDBA74] dark:bg-[#431407] dark:text-[#FED7AA] dark:border-[#9A3412]",
    Icon: AlertTriangle,
  },
  uncalibrated: {
    label: "Uncalibrated",
    classes:
      "bg-[#FFEDD5] text-[#9A3412] border-[#FDBA74] dark:bg-[#431407] dark:text-[#FED7AA] dark:border-[#9A3412]",
    Icon: AlertTriangle,
  },
  open: {
    label: "Open",
    classes:
      "bg-[#FFEDD5] text-[#9A3412] border-[#FDBA74] dark:bg-[#431407] dark:text-[#FED7AA] dark:border-[#9A3412]",
    Icon: AlertTriangle,
  },
  medium: {
    label: "Medium",
    classes:
      "bg-[#FEF3C7] text-[#92400E] border-[#FCD34D] dark:bg-[#451A03] dark:text-[#FDE68A] dark:border-[#92400E]",
    Icon: Clock,
  },
  estimated: {
    label: "Estimated",
    classes:
      "bg-[#FEF3C7] text-[#92400E] border-[#FCD34D] dark:bg-[#451A03] dark:text-[#FDE68A] dark:border-[#92400E]",
    Icon: Clock,
  },
  demo: {
    label: "Demo / Sample Data",
    classes:
      "bg-[#FEF3C7] text-[#92400E] border-[#FCD34D] dark:bg-[#451A03] dark:text-[#FDE68A] dark:border-[#92400E]",
    Icon: Info,
  },
  pending: {
    label: "Pending",
    classes:
      "bg-[#FEF3C7] text-[#92400E] border-[#FCD34D] dark:bg-[#451A03] dark:text-[#FDE68A] dark:border-[#92400E]",
    Icon: Clock,
  },
  draft: {
    label: "Draft",
    classes:
      "bg-[#FEF3C7] text-[#92400E] border-[#FCD34D] dark:bg-[#451A03] dark:text-[#FDE68A] dark:border-[#92400E]",
    Icon: Clock,
  },
  low: {
    label: "Low",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  completed: {
    label: "Completed",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  physically_verified: {
    label: "Physically Verified",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  healthy: {
    label: "Healthy",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  operational: {
    label: "Operational",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  configured: {
    label: "Configured",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  calibrated: {
    label: "Calibrated",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  active: {
    label: "Active",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  repaired: {
    label: "Repaired",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  finalized: {
    label: "Finalized",
    classes:
      "bg-[#DCFCE7] text-[#166534] border-[#86EFAC] dark:bg-[#052E16] dark:text-[#BBF7D0] dark:border-[#166534]",
    Icon: CheckCircle2,
  },
  processing: {
    label: "Processing",
    classes:
      "bg-[#DBEAFE] text-[#1E40AF] border-[#93C5FD] dark:bg-[#172554] dark:text-[#BFDBFE] dark:border-[#1E40AF]",
    Icon: Activity,
  },
  in_progress: {
    label: "In Progress",
    classes:
      "bg-[#DBEAFE] text-[#1E40AF] border-[#93C5FD] dark:bg-[#172554] dark:text-[#BFDBFE] dark:border-[#1E40AF]",
    Icon: Activity,
  },
  scheduled: {
    label: "Scheduled",
    classes:
      "bg-[#DBEAFE] text-[#1E40AF] border-[#93C5FD] dark:bg-[#172554] dark:text-[#BFDBFE] dark:border-[#1E40AF]",
    Icon: Clock,
  },
  uploaded: {
    label: "Uploaded",
    classes:
      "bg-[#DBEAFE] text-[#1E40AF] border-[#93C5FD] dark:bg-[#172554] dark:text-[#BFDBFE] dark:border-[#1E40AF]",
    Icon: UploadCloud,
  },
  ready: {
    label: "Ready",
    classes:
      "bg-[#DBEAFE] text-[#1E40AF] border-[#93C5FD] dark:bg-[#172554] dark:text-[#BFDBFE] dark:border-[#1E40AF]",
    Icon: Activity,
  },
  not_integrated: {
    label: "Not Integrated",
    classes:
      "bg-[#F1F5F9] text-[#334155] border-[#CBD5E1] dark:bg-[#1E293B] dark:text-[#CBD5E1] dark:border-[#475569]",
    Icon: SlidersHorizontal,
  },
  unconfigured: {
    label: "Unconfigured",
    classes:
      "bg-[#F1F5F9] text-[#334155] border-[#CBD5E1] dark:bg-[#1E293B] dark:text-[#CBD5E1] dark:border-[#475569]",
    Icon: PauseCircle,
  },
  disabled: {
    label: "Disabled",
    classes:
      "bg-[#F1F5F9] text-[#334155] border-[#CBD5E1] dark:bg-[#1E293B] dark:text-[#CBD5E1] dark:border-[#475569]",
    Icon: PauseCircle,
  },
};

export interface StatusBadgeProps {
  status: SemanticStatus | string;
  label?: string;
  className?: string;
  showIcon?: boolean;
}

export function StatusBadge({
  status,
  label,
  className,
  showIcon = true,
}: StatusBadgeProps) {
  const key = status.toLowerCase();
  const meta: StatusMeta = STATUS_MAP[key] ?? {
    label: status,
    classes:
      "bg-[#F1F5F9] text-[#334155] border-[#CBD5E1] dark:bg-[#1E293B] dark:text-[#CBD5E1] dark:border-[#475569]",
    Icon: Info,
  };
  const Icon = meta.Icon;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-xs font-medium border whitespace-nowrap",
        meta.classes,
        className
      )}
    >
      {showIcon && <Icon className="size-3.5 shrink-0" aria-hidden="true" />}
      <span>{label ?? meta.label}</span>
    </span>
  );
}
