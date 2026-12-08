import * as React from "react";
import Link from "next/link";
import { Info } from "lucide-react";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { cn } from "@/lib/utils";

export interface DemoDataBannerProps {
  title?: string;
  description: string;
  badgeLabel?: string;
  actionHref?: string;
  actionLabel?: string;
  className?: string;
}

export function DemoDataBanner({
  title = "Demo / Sample Data",
  description,
  badgeLabel = "Demo / Sample Data",
  actionHref,
  actionLabel,
  className,
}: DemoDataBannerProps) {
  return (
    <div
      role="status"
      className={cn(
        "flex flex-col gap-3 rounded-lg border border-border border-l-2 border-l-accent bg-card px-4 py-3 text-foreground shadow-sm dark:shadow-none sm:flex-row sm:items-center sm:justify-between",
        className
      )}
    >
      <div className="flex items-start gap-3">
        <Info
          className="mt-0.5 size-4 shrink-0 text-accent"
          strokeWidth={1.75}
          aria-hidden="true"
        />
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-heading text-xs font-semibold tracking-tight text-foreground">
              {title}
            </span>
            <StatusBadge status="demo" label={badgeLabel} showIcon={false} />
          </div>
          <p className="text-xs leading-relaxed text-muted-foreground">
            {description}
          </p>
        </div>
      </div>

      {actionHref && actionLabel && (
        <Link
          href={actionHref}
          className="inline-flex h-8 shrink-0 items-center justify-center rounded-md border border-border bg-raised px-3 text-xs font-medium text-foreground transition-colors duration-150 hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {actionLabel}
        </Link>
      )}
    </div>
  );
}
