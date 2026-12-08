"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Cpu, Menu, Plus, ScanLine } from "lucide-react";
import { AuthBadge } from "@/components/layout/AuthBadge";
import { Breadcrumbs } from "@/components/layout/Breadcrumbs";
import { ALL_NAV_ITEMS, isNavItemActive } from "@/components/layout/nav-items";
import { NotificationsPopover } from "@/components/layout/NotificationsPopover";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Button } from "@/components/ui/button";
import { useAiStatusQuery, useHealthQuery } from "@/lib/api/endpoints";
import { cn } from "@/lib/utils";
import { useAppDispatch } from "@/store";
import { setMobileNavOpen } from "@/store/slices/uiSlice";

export function Topbar() {
  const pathname = usePathname() || "/";
  const dispatch = useAppDispatch();
  const healthQuery = useHealthQuery();
  const aiStatusQuery = useAiStatusQuery();

  const apiHealthy =
    healthQuery.isSuccess && healthQuery.data?.status === "healthy";
  const apiOffline = healthQuery.isError;
  const geminiReady = Boolean(aiStatusQuery.data?.gemini?.configured);

  return (
    <header className="print:hidden sticky top-0 z-30 border-b border-border bg-card">
      {/* Upper Command Utility Band */}
      <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <Button
            type="button"
            variant="ghost"
            size="touch"
            onClick={() => dispatch(setMobileNavOpen(true))}
            aria-label="Open navigation menu"
            className="lg:hidden -ml-2 px-0"
          >
            <Menu className="size-5" strokeWidth={1.75} aria-hidden="true" />
          </Button>

          <Link
            href="/dashboard"
            className="flex items-center gap-2.5 rounded-md py-1 pr-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-raised text-foreground">
              <ScanLine
                className="size-4 text-accent"
                strokeWidth={1.75}
                aria-hidden="true"
              />
            </span>
            <div className="min-w-0">
              <span className="block truncate font-heading text-sm font-semibold tracking-tight text-foreground">
                RoadSight AI
              </span>
              <span className="hidden sm:block truncate font-mono text-xs leading-none text-muted-foreground">
                Survey &amp; Repair
              </span>
            </div>
          </Link>

          <span
            className="hidden md:block h-5 w-px bg-border"
            aria-hidden="true"
          />

          <div className="hidden md:block min-w-0">
            <Breadcrumbs />
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/settings"
            title="View backend, database, and AI subsystem diagnostics"
            className="hidden md:inline-flex h-8 items-center gap-2 rounded-md border border-border bg-raised/70 px-2.5 text-xs text-muted-foreground transition-colors duration-150 hover:bg-raised hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span
              aria-hidden="true"
              className={cn(
                "size-2 rounded-full",
                apiHealthy
                  ? "bg-emerald-600 dark:bg-emerald-400"
                  : apiOffline
                    ? "bg-red-600 dark:bg-red-400"
                    : "bg-amber-600 dark:bg-amber-400"
              )}
            />
            <span className="font-mono text-xs tabular-nums text-foreground">
              {healthQuery.isLoading
                ? "API…"
                : apiHealthy
                  ? "API Online"
                  : "API Offline"}
            </span>
            <span className="h-3 w-px bg-border" aria-hidden="true" />
            <Cpu
              className="size-3.5 shrink-0 text-muted-foreground"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <span className="font-mono text-xs">
              {aiStatusQuery.isLoading
                ? "AI…"
                : geminiReady
                  ? "Gemini Ready"
                  : "Gemini Off"}
            </span>
          </Link>

          <Button asChild variant="accent" size="sm" className="hidden sm:inline-flex">
            <Link href="/inspections">
              <Plus className="size-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span>Upload</span>
            </Link>
          </Button>

          <ThemeToggle />
          <NotificationsPopover />
          <AuthBadge />
        </div>
      </div>

      {/* Horizontal Top Navigation Bar (Desktop lg+) */}
      <nav
        aria-label="Primary Workspace Navigation"
        className="hidden lg:block border-t border-border bg-sidebar/60"
      >
        <div className="mx-auto flex max-w-[1440px] items-center gap-1 overflow-x-auto px-6 lg:px-8">
          {ALL_NAV_ITEMS.map((item) => {
            const active = isNavItemActive(pathname, item);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "relative inline-flex h-11 shrink-0 items-center gap-2 border-b-2 px-3 text-[13px] transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  active
                    ? "border-accent bg-card font-medium text-foreground"
                    : "border-transparent text-muted-foreground hover:bg-raised/60 hover:text-foreground"
                )}
              >
                <Icon
                  className={cn(
                    "size-4 shrink-0",
                    active ? "text-foreground" : "text-muted-foreground"
                  )}
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <span className="whitespace-nowrap">
                  {item.shortLabel ?? item.label}
                </span>
              </Link>
            );
          })}
        </div>
      </nav>
    </header>
  );
}
