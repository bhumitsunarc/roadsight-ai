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
  isDemo?: boolean;
}

export function StatCard({
  label,
  value,
  icon: Icon,
  footer,
  sourceBadge,
  className,
  isDemo,
}: StatCardProps) {
  return (
    <Card
      className={cn(
        "p-4 transition-colors duration-150",
        isDemo && "border-l-2 border-l-accent",
        className
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-muted-foreground leading-4">
          {label}
        </span>
        <Icon
          className="size-4 shrink-0 text-muted-foreground"
          strokeWidth={1.5}
          aria-hidden="true"
        />
      </div>

      <div className="mt-2 font-mono text-2xl font-semibold tabular-nums tracking-tight text-foreground">
        {value}
      </div>

      {(footer || sourceBadge) && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2 text-xs text-muted-foreground">
          <span className="truncate">{footer}</span>
          {sourceBadge}
        </div>
      )}
    </Card>
  );
}
