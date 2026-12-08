import * as React from "react";
import type { LucideIcon } from "lucide-react";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export interface StatCardProps {
  label: string;
  value: string | number;
  icon: LucideIcon;
  footer?: React.ReactNode;
  sourceBadge?: React.ReactNode;
  className?: string;
}

export function StatCard({
  label,
  value,
  icon: Icon,
  footer,
  sourceBadge,
  className,
}: StatCardProps) {
  return (
    <Card
      className={cn(
        "p-4 transition-colors duration-150 hover:border-primary/40",
        className
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-muted-foreground leading-4">
          {label}
        </span>
        <span className="inline-flex size-7 shrink-0 items-center justify-center rounded-md border border-border/70 bg-muted text-muted-foreground">
          <Icon className="size-4" strokeWidth={1.75} aria-hidden="true" />
        </span>
      </div>

      <div className="mt-2 font-mono text-2xl font-bold tabular-nums tracking-tight text-foreground">
        {value}
      </div>

      {(footer || sourceBadge) && (
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2 text-xs text-muted-foreground">
          <span className="truncate">{footer}</span>
          {sourceBadge}
        </div>
      )}
    </Card>
  );
}
