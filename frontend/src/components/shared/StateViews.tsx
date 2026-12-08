import * as React from "react";
import { AlertOctagon, Inbox, RefreshCw, type LucideIcon } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { ApiError } from "@/lib/api/types";
import { cn } from "@/lib/utils";

export interface LoadingStateProps {
  rows?: number;
  cards?: number;
  className?: string;
}

export function LoadingState({
  rows = 4,
  cards = 0,
  className,
}: LoadingStateProps) {
  return (
    <div
      className={cn("space-y-4", className)}
      aria-busy="true"
      aria-live="polite"
    >
      {cards > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: cards }).map((_, idx) => (
            <Card key={idx} className="p-4 space-y-3">
              <div className="flex items-center justify-between">
                <Skeleton className="h-3.5 w-28" />
                <Skeleton className="size-7 rounded-md" />
              </div>
              <Skeleton className="h-7 w-24" />
              <Skeleton className="h-3 w-36" />
            </Card>
          ))}
        </div>
      )}

      {rows > 0 && (
        <Card className="p-4 space-y-3">
          <Skeleton className="h-4 w-44" />
          <div className="space-y-2.5">
            {Array.from({ length: rows }).map((_, idx) => (
              <Skeleton key={idx} className="h-10 w-full" />
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

export interface EmptyStateProps {
  icon?: LucideIcon;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  actionSlot?: React.ReactNode;
  className?: string;
}

export function EmptyState({
  icon: Icon = Inbox,
  title,
  description,
  actionLabel,
  onAction,
  actionSlot,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/60 px-6 py-10 text-center",
        className
      )}
    >
      <div className="mb-3 inline-flex size-10 items-center justify-center rounded-lg border border-border bg-muted text-muted-foreground">
        <Icon className="size-5" strokeWidth={1.75} aria-hidden="true" />
      </div>
      <h3 className="font-heading text-sm font-semibold text-foreground">
        {title}
      </h3>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-muted-foreground">
        {description}
      </p>
      {(actionLabel && onAction) || actionSlot ? (
        <div className="mt-4">
          {actionSlot ?? (
            <Button variant="primary" size="sm" onClick={onAction}>
              {actionLabel}
            </Button>
          )}
        </div>
      ) : null}
    </div>
  );
}

export interface ErrorStateProps {
  title?: string;
  error?: ApiError | Error | null;
  message?: string;
  onRetry?: () => void;
  className?: string;
}

export function ErrorState({
  title = "Unable to load data",
  error,
  message,
  onRetry,
  className,
}: ErrorStateProps) {
  const apiErr =
    error && typeof error === "object" && "code" in error
      ? (error as ApiError)
      : null;
  const resolvedMessage =
    message ??
    apiErr?.message ??
    (error instanceof Error ? error.message : "An unexpected error occurred.");

  return (
    <Alert variant="destructive" className={className}>
      <AlertOctagon className="size-4" aria-hidden="true" />
      <AlertTitle className="flex flex-wrap items-center gap-2">
        <span>{title}</span>
        {apiErr?.code && (
          <code className="rounded bg-destructive/15 px-1.5 py-0.5 font-mono text-[11px]">
            {apiErr.code}
          </code>
        )}
      </AlertTitle>
      <AlertDescription className="mt-1 space-y-2">
        <p>{resolvedMessage}</p>
        {apiErr?.requestId && (
          <p className="font-mono text-[11px]">
            Request ID: {apiErr.requestId}
          </p>
        )}
        {onRetry && (
          <Button
            variant="outline"
            size="sm"
            onClick={onRetry}
            className="mt-1 border-red-800/30 text-[#991B1B] hover:bg-destructive/10 hover:text-[#991B1B] dark:border-destructive/40 dark:text-red-300 dark:hover:text-red-200"
          >
            <RefreshCw className="size-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        )}
      </AlertDescription>
    </Alert>
  );
}
