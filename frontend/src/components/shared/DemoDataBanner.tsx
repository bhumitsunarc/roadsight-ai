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
        "flex flex-col gap-2 rounded-lg border border-amber-300 bg-amber-50/75 px-3.5 py-2.5 text-amber-950 dark:border-amber-800/80 dark:bg-amber-950/35 dark:text-amber-100 sm:flex-row sm:items-center sm:justify-between",
        className
      )}
    >
      <div className="flex items-start gap-2.5">
        <Info
          className="mt-0.5 size-4 shrink-0 text-amber-700 dark:text-amber-300"
          aria-hidden="true"
        />
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-heading text-xs font-semibold tracking-tight">
              {title}
            </span>
            <StatusBadge status="demo" label={badgeLabel} showIcon={false} />
          </div>
          <p className="text-xs leading-relaxed text-amber-900/90 dark:text-amber-200/90">
            {description}
          </p>
        </div>
      </div>

      {actionHref && actionLabel && (
        <Link
          href={actionHref}
          className="inline-flex h-8 shrink-0 items-center justify-center rounded-md border border-amber-400 bg-white/80 px-3 text-xs font-medium text-amber-950 transition-colors duration-150 hover:bg-white dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-100 dark:hover:bg-amber-900/70"
        >
          {actionLabel}
        </Link>
      )}
    </div>
  );
}
