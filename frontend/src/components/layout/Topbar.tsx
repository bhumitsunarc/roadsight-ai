"use client";

import * as React from "react";
import Link from "next/link";
import { Activity, AlertCircle, Cpu, Menu } from "lucide-react";
import { AuthBadge } from "@/components/layout/AuthBadge";
import { Breadcrumbs } from "@/components/layout/Breadcrumbs";
import { NotificationsPopover } from "@/components/layout/NotificationsPopover";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Button } from "@/components/ui/button";
import { useAiStatusQuery, useHealthQuery } from "@/lib/api/endpoints";
import { cn } from "@/lib/utils";
import { useAppDispatch } from "@/store";
import { setMobileNavOpen } from "@/store/slices/uiSlice";

export function Topbar() {
  const dispatch = useAppDispatch();
  const healthQuery = useHealthQuery();
  const aiStatusQuery = useAiStatusQuery();

  const apiHealthy = healthQuery.isSuccess && healthQuery.data?.status === "healthy";
  const apiOffline = healthQuery.isError;
  const geminiReady = Boolean(aiStatusQuery.data?.gemini?.configured);

  return (
    <header className="print:hidden sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-3 border-b border-border bg-card/95 px-3 backdrop-blur sm:px-5">
      <div className="flex min-w-0 items-center gap-2.5">
        <Button
          type="button"
          variant="ghost"
          size="touch"
          onClick={() => dispatch(setMobileNavOpen(true))}
          aria-label="Open navigation menu"
          className="lg:hidden px-0 w-[44px]"
        >
          <Menu className="size-5" aria-hidden="true" />
        </Button>

        <Breadcrumbs />
      </div>

      <div className="flex items-center gap-1.5 sm:gap-2">
        <Link
          href="/settings"
          title="View backend, database, and AI subsystem status"
          className={cn(
            "hidden md:inline-flex items-center gap-2 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            apiHealthy
              ? "border-green-300 bg-green-50 text-green-900 hover:bg-green-100 dark:border-green-800 dark:bg-green-950/50 dark:text-green-200"
              : apiOffline
              ? "border-red-300 bg-red-50 text-red-900 hover:bg-red-100 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200"
              : "border-border bg-muted text-muted-foreground"
          )}
        >
          {apiOffline ? (
            <AlertCircle className="size-3.5 shrink-0" aria-hidden="true" />
          ) : (
            <Activity className="size-3.5 shrink-0" aria-hidden="true" />
          )}
          <span className="font-mono text-[11px]">
            {healthQuery.isLoading
              ? "API..."
              : apiHealthy
              ? "API Online"
              : "API Offline"}
          </span>
          <span className="text-border">|</span>
          <Cpu className="size-3.5 shrink-0" aria-hidden="true" />
          <span className="font-mono text-[11px]">
            {aiStatusQuery.isLoading
              ? "AI..."
              : geminiReady
              ? "Gemini Ready"
              : "Gemini Off"}
          </span>
        </Link>

        <ThemeToggle />
        <NotificationsPopover />
        <AuthBadge />
      </div>
    </header>
  );
}
