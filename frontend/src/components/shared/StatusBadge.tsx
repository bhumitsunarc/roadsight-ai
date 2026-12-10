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
  | "weights_missing"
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
      "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/60 dark:text-red-200 dark:border-red-900",
    Icon: AlertOctagon,
  },
  failed: {
    label: "Failed",
    classes:
      "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/60 dark:text-red-200 dark:border-red-900",
    Icon: AlertOctagon,
  },
  unreachable: {
    label: "Unreachable",
    classes:
      "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/60 dark:text-red-200 dark:border-red-900",
    Icon: AlertOctagon,
  },
  high: {
    label: "High",
    classes:
      "bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-950/60 dark:text-orange-200 dark:border-orange-900",
    Icon: AlertTriangle,
  },
  uncalibrated: {
    label: "Uncalibrated",
    classes:
      "bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-950/60 dark:text-orange-200 dark:border-orange-900",
    Icon: AlertTriangle,
  },
  weights_missing: {
    label: "Weights Missing",
    classes:
      "bg-amber-50 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-900",
    Icon: AlertTriangle,
  },
  open: {
    label: "Open",
    classes:
      "bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-950/60 dark:text-orange-200 dark:border-orange-900",
    Icon: AlertTriangle,
  },
  medium: {
    label: "Medium",
    classes:
      "bg-amber-50 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-900",
    Icon: Clock,
  },
  estimated: {
    label: "Estimated",
    classes:
      "bg-amber-50 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-900",
    Icon: Clock,
  },
  demo: {
    label: "Demo / Sample Data",
    classes:
      "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950/50 dark:text-amber-200 dark:border-amber-800",
    Icon: Info,
  },
  pending: {
    label: "Pending",
    classes:
      "bg-amber-50 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-900",
    Icon: Clock,
  },
  draft: {
    label: "Draft",
    classes:
      "bg-amber-50 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-900",
    Icon: Clock,
  },
  low: {
    label: "Low",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  completed: {
    label: "Completed",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  physically_verified: {
    label: "Physically Verified",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  healthy: {
    label: "Healthy",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  operational: {
    label: "Operational",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  configured: {
    label: "Configured",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  calibrated: {
    label: "Calibrated",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  active: {
    label: "Active",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  repaired: {
    label: "Repaired",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  finalized: {
    label: "Finalized",
    classes:
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-900",
    Icon: CheckCircle2,
  },
  processing: {
    label: "Processing",
    classes:
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-900",
    Icon: Activity,
  },
  in_progress: {
    label: "In Progress",
    classes:
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-900",
    Icon: Activity,
  },
  scheduled: {
    label: "Scheduled",
    classes:
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-900",
    Icon: Clock,
  },
  uploaded: {
    label: "Uploaded",
    classes:
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-900",
    Icon: UploadCloud,
  },
  ready: {
    label: "Ready",
    classes:
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-900",
    Icon: Activity,
  },
  not_integrated: {
    label: "Not Integrated",
    classes:
      "bg-muted text-muted-foreground border-border",
    Icon: SlidersHorizontal,
  },
  unconfigured: {
    label: "Unconfigured",
    classes:
      "bg-muted text-muted-foreground border-border",
    Icon: PauseCircle,
  },
  disabled: {
    label: "Disabled",
    classes:
      "bg-muted text-muted-foreground border-border",
    Icon: PauseCircle,
  },
};

export interface StatusBadgeProps {
  status: SemanticStatus | string;
  label?: string;
  className?: string;
  showIcon?: boolean;
  isDemo?: boolean;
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
    classes: "bg-muted text-muted-foreground border-border",
    Icon: Info,
  };
  const Icon = meta.Icon;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        meta.classes,
        className
      )}
    >
      {showIcon && (
        <Icon className="size-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
      )}
      <span>{label ?? meta.label}</span>
    </span>
  );
}
