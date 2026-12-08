"use client";

import * as React from "react";
import { MobileNav } from "@/components/layout/MobileNav";
import { Topbar } from "@/components/layout/Topbar";

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <a
        href="#main-workspace"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-xs focus:font-medium focus:text-on-primary"
      >
        Skip to workspace
      </a>

      <Topbar />
      <MobileNav />

      <main
        id="main-workspace"
        tabIndex={-1}
        className="flex-1 px-4 py-6 sm:px-6 lg:px-8 focus:outline-none"
      >
        <div className="mx-auto w-full max-w-[1440px]">{children}</div>
      </main>
    </div>
  );
}
